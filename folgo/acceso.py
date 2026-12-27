"""Contraseña, segundo factor, GitHub y sesiones. Un solo dueño: no hay registro de usuarios."""
import base64
import hashlib
import hmac
import secrets
import struct
import threading
import time
import urllib.parse

from . import bd, config
from .fuentes import pedir

COOKIE = "__Host-folgo" if config.SEGURO else "folgo"
COOKIE_IDA = "__Host-folgo-ida" if config.SEGURO else "folgo-ida"
VENTANA, TOPE_IP, TOPE_TOTAL = 900, 5, 40
LARGO_MIN = 12
_uno = threading.Lock()      # de uno en uno: scrypt gasta 32 MB y un código no puede valer dos veces a la vez


# --- contraseña -----------------------------------------------------------
def _scrypt(clave, sal):
    with _uno:
        return hashlib.scrypt(clave.encode(), salt=sal, n=2**15, r=8, p=1, maxmem=2**26, dklen=32)


def poner_clave(clave):
    clave = clave.strip()
    if len(clave) < LARGO_MIN:
        raise ValueError(f"La contraseña necesita al menos {LARGO_MIN} caracteres.")
    sal = secrets.token_bytes(16)
    bd.guardar("clave", {"sal": sal.hex(), "resumen": _scrypt(clave, sal).hex()})
    cerrar_todas()


_inicial = None


def sin_estrenar():
    """Recién instalado: nadie puede entrar todavía."""
    return not bd.leer("clave") and not hay_github()


def codigo_inicial():
    """Solo sale en la consola del servidor: demuestra que quien pone la primera contraseña es quien lo instala."""
    global _inicial
    if not _inicial:
        t = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(12))
        _inicial = "-".join((t[:4], t[4:8], t[8:]))
    return _inicial


def estrenar(codigo, clave):
    """Pone la primera contraseña. El código vale una vez y nunca sirve si ya hay contraseña."""
    global _inicial
    limpio = "".join(x for x in codigo.upper() if x.isalnum())
    if not _inicial or not sin_estrenar() or not hmac.compare_digest(limpio.encode(), _inicial.replace("-", "").encode()):
        return False
    poner_clave(clave)
    _inicial = None
    return True


def clave_bien(clave):
    g = bd.leer("clave")
    # sin contraseña puesta se hace el mismo trabajo, para que el tiempo no lo delate
    sal, esperado = (bytes.fromhex(g["sal"]), bytes.fromhex(g["resumen"])) if g else (b"0" * 16, b"")
    clave = clave[:1024]
    # al pegarla se cuela a veces un espacio; primero tal cual, por si una contraseña antigua lo lleva de verdad
    return any(hmac.compare_digest(_scrypt(c, sal), esperado) for c in dict.fromkeys((clave, clave.strip())))


# --- segundo factor (TOTP, RFC 6238) ---------------------------------------
def totp(secreto, paso):
    d = hmac.new(base64.b32decode(secreto), struct.pack(">Q", paso), hashlib.sha1).digest()
    o = d[-1] & 15
    return f"{(struct.unpack('>I', d[o:o + 4])[0] & 0x7FFFFFFF) % 10**6:06d}"


def _codigo_bien(secreto, codigo, ultimo=0):
    ahora = int(time.time()) // 30
    for paso in (ahora - 1, ahora, ahora + 1):
        if paso > ultimo and hmac.compare_digest(totp(secreto, paso).encode(), codigo.encode()):
            return paso
    return None


def codigo_bien(codigo):
    """Cada código vale una sola vez."""
    with _uno:
        g = bd.leer("totp")
        paso = _codigo_bien(g["secreto"], codigo.replace(" ", ""), g.get("ultimo", 0))
        if paso:
            bd.guardar("totp", {**g, "ultimo": paso})
    return bool(paso)


def tiene_totp():
    return bool(bd.leer("totp"))


def nuevo_totp():
    s = base64.b32encode(secrets.token_bytes(20)).decode()
    bd.guardar("totp_nuevo", {"secreto": s, "caduca": time.time() + 600})
    return s, "otpauth://totp/Folgo?" + urllib.parse.urlencode({"secret": s, "issuer": "Folgo"})


def activar_totp(codigo):
    g = bd.leer("totp_nuevo")
    paso = g and g["caduca"] > time.time() and _codigo_bien(g["secreto"], codigo.replace(" ", ""))
    if not paso:
        return False
    bd.guardar("totp", {"secreto": g["secreto"], "ultimo": paso})
    bd.guardar("totp_nuevo", None)
    return True


# --- límite de intentos ------------------------------------------------------
def anotar_intento(ip, via="clave"):
    """Reserva el intento ANTES de comprobar nada: así una ráfaga en paralelo no se cuela. False = bloqueado.

    Cada vía lleva su cuenta: quien ataque la contraseña no puede cerrarle al dueño la entrada con GitHub.
    """
    ahora, ip = int(time.time()), f"{via}:{ip}"
    with bd.abrir() as c:
        c.execute("BEGIN IMMEDIATE")
        c.execute("DELETE FROM intento WHERE cuando<?", (ahora - VENTANA,))
        total = c.execute("SELECT COUNT(*) FROM intento WHERE ip LIKE ?", (via + ":%",)).fetchone()[0]
        de_ip = c.execute("SELECT COUNT(*) FROM intento WHERE ip=?", (ip,)).fetchone()[0]
        if de_ip >= TOPE_IP or total >= TOPE_TOTAL:
            return False
        c.execute("INSERT INTO intento VALUES(?,?)", (ahora, ip))
    return True


def limpiar():
    """Las IP de los intentos y las sesiones caducadas no se guardan ni un ciclo de más."""
    ahora = int(time.time())
    with bd.abrir() as c:
        c.execute("DELETE FROM intento WHERE cuando<?", (ahora - VENTANA,))
        c.execute("DELETE FROM sesion WHERE caduca<?", (ahora,))


def olvidar_intentos(ip, via="clave"):
    with bd.abrir() as c:
        c.execute("DELETE FROM intento WHERE ip=?", (f"{via}:{ip}",))


# --- sesiones ----------------------------------------------------------------
def _huella(t):
    return hashlib.sha256(t.encode()).hexdigest()


def abrir_sesion(metodo, aparato):
    t, ahora = secrets.token_urlsafe(32), int(time.time())
    with bd.abrir() as c:
        c.execute("DELETE FROM sesion WHERE caduca<?", (ahora,))
        c.execute("INSERT INTO sesion VALUES(?,?,?,?,?,?)",
                  (_huella(t), ahora, ahora, ahora + config.DIAS_SESION * 86400, metodo, (aparato or "")[:200]))
    return t


def sesion(t):
    """Huella de la sesión si sigue viva."""
    if not t:
        return None
    h, ahora = _huella(t), int(time.time())
    with bd.abrir() as c:
        f = c.execute("SELECT vista FROM sesion WHERE huella=? AND caduca>?", (h, ahora)).fetchone()
        if f and ahora - f["vista"] > 300:
            c.execute("UPDATE sesion SET vista=? WHERE huella=?", (ahora, h))
    return h if f else None


def sesiones(actual):
    with bd.abrir() as c:
        return [{"id": r["huella"][:16], "creada": r["creada"], "vista": r["vista"], "metodo": r["metodo"],
                 "aparato": r["aparato"], "esta": r["huella"] == actual}
                for r in c.execute("SELECT * FROM sesion WHERE caduca>? ORDER BY vista DESC", (int(time.time()),))]


def reciente(huella, segundos=600):
    with bd.abrir() as c:
        return bool(c.execute("SELECT 1 FROM sesion WHERE huella=? AND creada>?", (huella, int(time.time()) - segundos)).fetchone())


def cerrar(huella):
    with bd.abrir() as c:
        c.execute("DELETE FROM sesion WHERE huella=?", (huella,))


def cerrar_una(i, actual):
    """Por el trozo de huella que se enseña en la lista. La propia no: para eso está Salir."""
    with bd.abrir() as c:
        return c.execute("DELETE FROM sesion WHERE substr(huella,1,16)=? AND huella<>?", (i, actual)).rowcount > 0


def cerrar_todas(menos=""):
    with bd.abrir() as c:
        c.execute("DELETE FROM sesion WHERE huella<>?", (menos,))


# --- GitHub --------------------------------------------------------------------
def hay_github():
    return bool(config.GITHUB_ID and config.GITHUB_SECRETO and config.GITHUB_PERMITIDOS)


def ida_github():
    """(dirección de GitHub, valor de la cookie que ata la vuelta a este navegador)"""
    estado, verificador = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    reto = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()
    # sin «scope»: solo se lee el perfil público, lo justo para saber quién eres
    return "https://github.com/login/oauth/authorize?" + urllib.parse.urlencode({
        "client_id": config.GITHUB_ID, "redirect_uri": config.URL + "/acceso/github/vuelta", "state": estado,
        "allow_signup": "false", "code_challenge": reto, "code_challenge_method": "S256"}), f"{estado}.{verificador}"


def vuelta_mia(estado, galleta):
    """La vuelta la empezó este mismo navegador."""
    guardado = (galleta or "").partition(".")[0]
    return bool(guardado) and hmac.compare_digest(guardado.encode(), (estado or "").encode())


def vuelta_github(codigo, estado, galleta):
    if not (codigo and vuelta_mia(estado, galleta)):
        return False
    verificador = galleta.partition(".")[2]
    t, _ = pedir("https://github.com/login/oauth/access_token", datos={
        "client_id": config.GITHUB_ID, "client_secret": config.GITHUB_SECRETO, "code": codigo,
        "redirect_uri": config.URL + "/acceso/github/vuelta", "code_verifier": verificador})
    if "access_token" not in t:
        return False
    yo, _ = pedir("https://api.github.com/user", cabeceras={"Authorization": "Bearer " + t["access_token"]})
    return str(yo.get("id")) in config.GITHUB_PERMITIDOS
