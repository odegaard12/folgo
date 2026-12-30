"""Servidor web. Todo exige sesión salvo lo que está en PUBLICO."""
import functools
import ipaddress
import json
import logging
import os
import secrets
from pathlib import Path
from urllib.parse import urlencode

from starlette.applications import Starlette
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, RedirectResponse, Response
from starlette.routing import Route

from . import acceso, bd, cambios, conexiones, config, datos, privacidad, sincro, subida
from .cambios import Fallo
from .fuentes import Limite, SinPermiso, strava
from .fuentes.archivos import NoSirve

log = logging.getLogger("folgo")
WEB = Path(__file__).parent / "web"
PUBLICO = {"/acceso", "/acceso/opciones", "/acceso/primera", "/acceso/github", "/acceso/github/vuelta", "/acceso.css", "/acceso.js",
           "/icono.svg", "/icono.png"}
ESTATICOS = {"/": "index.html", "/acceso": "acceso.html"} | {
    "/" + p.relative_to(WEB).as_posix(): p.relative_to(WEB).as_posix()
    for p in WEB.rglob("*") if p.is_file() and p.suffix != ".html"}
CABECERAS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; "
                               "img-src 'self' data: blob: https://tile.openstreetmap.org; connect-src 'self'; "
                               "manifest-src 'self'; worker-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
    "X-Robots-Tag": "noindex, nofollow", "Cache-Control": "no-store",
}
if config.SEGURO:
    CABECERAS["Strict-Transport-Security"] = "max-age=31536000"


class Portero:
    """Sesión, origen de las peticiones que cambian algo y cabeceras de seguridad, en un solo sitio."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        r = Request(scope, receive)

        async def con_cabeceras(m):
            if m["type"] == "http.response.start":
                puestas = {k.lower() for k, _ in m["headers"]}
                m["headers"] = list(m["headers"]) + [
                    (k.lower().encode(), v.encode()) for k, v in CABECERAS.items() if k.lower().encode() not in puestas]
            await send(m)

        resp = await self._mirar(r)
        await (resp or self.app)(scope, receive, con_cabeceras)

    async def _mirar(self, r):
        if r.method not in ("GET", "HEAD"):
            tipo = "application/octet-stream" if r.url.path == "/api/importar/trozo" else "application/json"
            if r.headers.get("origin") != config.URL or r.headers.get("content-type", "").split(";")[0] != tipo:
                return JSONResponse({"error": "Petición rechazada"}, 403)
        r.scope["sesion"] = await run_in_threadpool(acceso.sesion, r.cookies.get(acceso.COOKIE))
        if r.scope["sesion"] or r.url.path in PUBLICO:
            return None
        if r.url.path == "/":
            return RedirectResponse("/acceso", 303)
        return JSONResponse({"error": "Hay que entrar"}, 401)


def api(f):
    """Cuerpo JSON con tamaño limitado, trabajo en un hilo aparte y errores sin detalles internos."""
    @functools.wraps(f)
    async def dentro(r):
        cuerpo, tope = {}, 524288 if r.scope.get("sesion") else 65536      # un plan largo con sus notas pasa de 64 KB
        if r.method == "POST":
            crudo = b""
            async for trozo in r.stream():
                crudo += trozo
                if len(crudo) > tope:
                    return JSONResponse({"error": "Demasiado grande"}, 413)
            try:
                cuerpo = json.loads(crudo or b"{}")
                json.dumps(cuerpo, ensure_ascii=False, allow_nan=False).encode()     # ni letras rotas ni números infinitos
            except (ValueError, RecursionError):
                cuerpo = None
            if not isinstance(cuerpo, dict):
                return JSONResponse({"error": "Petición no válida"}, 400)
        try:
            s = await run_in_threadpool(f, r, cuerpo)
        except Fallo as e:
            return JSONResponse({"error": e.texto}, e.codigo)
        except NoSirve as e:
            return JSONResponse({"error": str(e)}, 400)
        except Exception:      # contestar aquí y no más arriba: así también esta respuesta lleva las cabeceras de seguridad
            log.exception("%s %s", r.method, r.scope["route"].path)
            return JSONResponse({"error": "Algo ha fallado en el servidor. Mira su registro."}, 500)
        return s if isinstance(s, Response) else JSONResponse(s if s is not None else {"bien": True})
    return dentro


def _ip(r):
    # si la cabecera es una lista, lo último es lo que añadió tu proxy; lo anterior lo puede inventar cualquiera
    puesta = config.CABECERA_IP and r.headers.get(config.CABECERA_IP, "").split(",")[-1].strip()
    ip = (puesta or (r.client.host if r.client else "?"))[:64]
    try:
        x = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if x.version == 4:
        return ip
    # a cada casa con IPv6 le dan una /64 entera: contar por dirección dejaría intentos sin fin
    return str(x.ipv4_mapped or ipaddress.ip_network((int(x) >> 64 << 64, 64)))


def _galleta(resp, nombre, valor, segundos):
    resp.set_cookie(nombre, valor, max_age=segundos, httponly=True, secure=config.SEGURO, samesite="lax", path="/")
    return resp


def _entrar(r, metodo, resp):
    t = acceso.abrir_sesion(metodo, r.headers.get("user-agent"))
    return _galleta(resp, acceso.COOKIE, t, config.DIAS_SESION * 86400)


# --- acceso ---------------------------------------------------------------------
def opciones(r, _):
    return {"github": acceso.hay_github(), "clave": bool(bd.leer("clave")), "codigo": acceso.tiene_totp(),
            "estrenar": acceso.sin_estrenar()}


def primera(r, d):
    if not acceso.anotar_intento(_ip(r), "primera"):
        raise Fallo(429, "Demasiados intentos. Espera 15 minutos.")
    clave = str(d.get("clave", "")).strip()
    if not acceso.LARGO_MIN <= len(clave) <= 1024:
        raise Fallo(400, f"La contraseña necesita al menos {acceso.LARGO_MIN} caracteres.")
    if not acceso.estrenar(str(d.get("codigo", ""))[:40], clave):
        raise Fallo(403, "Ese código no es el que sale en la consola del servidor.")
    return _entrar(r, "contraseña", JSONResponse({"bien": True}))


def entrar(r, d):
    ip = _ip(r)
    if not acceso.anotar_intento(ip):
        raise Fallo(429, "Demasiados intentos. Espera 15 minutos.")
    bien = acceso.clave_bien(str(d.get("clave", "")))
    if bien and acceso.tiene_totp():
        bien = acceso.codigo_bien(str(d.get("codigo", "")))
    if not bien:
        # con segundo factor no se dice cuál de los dos falla
        raise Fallo(401, "La contraseña o el código no son correctos." if acceso.tiene_totp() else "La contraseña no es correcta.")
    acceso.olvidar_intentos(ip)
    return _entrar(r, "contraseña", JSONResponse({"bien": True}))


def github(r, _):
    if not acceso.hay_github():
        raise Fallo(404, "GitHub no está configurado")
    url, galleta = acceso.ida_github()
    return _galleta(RedirectResponse(url, 303), acceso.COOKIE_IDA, galleta, 600)


def github_vuelta(r, _):
    if not acceso.hay_github() or not acceso.vuelta_mia(r.query_params.get("state"), r.cookies.get(acceso.COOKIE_IDA)):
        return RedirectResponse("/acceso?error=github", 303)   # no gasta intentos: lo puede provocar otra web
    if not acceso.anotar_intento(_ip(r), "github"):
        return RedirectResponse("/acceso?error=limite", 303)
    try:
        bien = acceso.vuelta_github(r.query_params.get("code"), r.query_params.get("state"),
                                    r.cookies.get(acceso.COOKIE_IDA))
    except Exception:
        bien = False
    if not bien:
        return RedirectResponse("/acceso?error=github", 303)
    acceso.olvidar_intentos(_ip(r), "github")
    return _galleta(_entrar(r, "GitHub", RedirectResponse("/", 303)), acceso.COOKIE_IDA, "", 0)


def salir(r, _):
    acceso.cerrar(r.scope["sesion"])
    return _galleta(JSONResponse({"bien": True}), acceso.COOKIE, "", 0)


def _otra_vez(r, d):
    """Lo delicado pide la contraseña aunque haya sesión. Quien solo entra con GitHub no tiene: vale haber entrado hace poco."""
    if not bd.leer("clave"):
        if not acceso.reciente(r.scope["sesion"]):
            raise Fallo(403, "Por seguridad, sal, vuelve a entrar con GitHub y repítelo antes de 10 minutos.")
        return
    if not acceso.anotar_intento(_ip(r), "dentro"):
        raise Fallo(429, "Demasiados intentos. Espera 15 minutos.")
    if not acceso.clave_bien(str(d.get("clave", ""))):
        raise Fallo(403, "La contraseña no es correcta.")
    acceso.olvidar_intentos(_ip(r), "dentro")


def seguridad(r, _):
    return {"sesiones": acceso.sesiones(r.scope["sesion"]), "codigo": acceso.tiene_totp(),
            "github": acceso.hay_github(), "clave": bool(bd.leer("clave")), "copias": bd.copias()}


def codigo_nuevo(r, d):
    _otra_vez(r, d)
    s, url = acceso.nuevo_totp()
    return {"secreto": s, "url": url}


def codigo_activar(r, d):
    if not acceso.activar_totp(str(d.get("codigo", ""))):
        raise Fallo(400, "Ese código no vale. Mira que la hora del móvil sea la correcta.")
    acceso.cerrar_todas(menos=r.scope["sesion"])


def cerrar_otras(r, d):
    """Todas las demás, o solo la que se diga."""
    if d.get("id") is None:
        return acceso.cerrar_todas(menos=r.scope["sesion"])
    if not acceso.cerrar_una(str(d["id"]), r.scope["sesion"]):
        raise Fallo(404, "Esa sesión ya estaba cerrada.")


# --- conectar fuentes ---------------------------------------------------------------
def conectar(r, d):
    f, v, aviso = str(d.get("fuente")), d.get("valores"), None
    try:
        if v is None:
            aviso = conexiones.quitar(f)
        else:
            conexiones.guardar(f, v if isinstance(v, dict) else {})
    except conexiones.NoVale as e:
        raise Fallo(400, str(e)) from None
    sincro.pedir_ya()
    return {"bien": True, "aviso": aviso}


# --- mis datos ------------------------------------------------------------------------
def mis_datos(r, _):
    ruta = privacidad.exportar()
    return FileResponse(ruta, media_type="application/zip", filename="folgo-mis-datos.zip", background=BackgroundTask(os.unlink, ruta))


def borrar(r, d):
    _otra_vez(r, d)
    if subida.estado()["fase"] == "leyendo":
        raise Fallo(409, "Hay una importación en marcha. Espera a que acabe.")
    with sincro.parada() as quieta:
        if not quieta:
            raise Fallo(409, "Está sincronizando. Prueba en un minuto.")
        if d.get("que") in ("todo", "archivo"):
            subida.cancelar()                      # lo que se estaba subiendo también es suyo
        try:
            return {"bien": True, "aviso": privacidad.borrar(d.get("que"))}
        except privacidad.NoSePuede as e:
            raise Fallo(400, str(e)) from None


# --- Strava -----------------------------------------------------------------------
def strava_ida(r, _):
    if not (config.STRAVA_ID and config.STRAVA_SECRETO):
        raise Fallo(404, "Faltan STRAVA_CLIENT_ID y STRAVA_CLIENT_SECRET")
    estado = secrets.token_urlsafe(24)
    url = "https://www.strava.com/oauth/authorize?" + urlencode({
        "client_id": config.STRAVA_ID, "redirect_uri": config.URL + "/strava/vuelta", "response_type": "code",
        "scope": "activity:read_all", "state": estado})
    return _galleta(RedirectResponse(url, 303), acceso.COOKIE_IDA, estado, 600)


def strava_vuelta(r, _):
    q, g = r.query_params, r.cookies.get(acceso.COOKIE_IDA) or ""
    if g and q.get("code") and secrets.compare_digest(g.encode(), q.get("state", "").encode()):
        try:
            strava.canjear(grant_type="authorization_code", code=q["code"])
            sincro.pedir_ya()
        except (SinPermiso, Limite, RuntimeError, OSError, ValueError, KeyError):
            pass  # el estado de la fuente ya dirá que no está conectada
    return _galleta(RedirectResponse("/#datos", 303), acceso.COOKIE_IDA, "", 0)


# --- datos ------------------------------------------------------------------------
def todo(r, _):
    return {**datos.todo(), "conexiones": conexiones.estado(), "trabajando": sincro.trabajando()}


def rutas(r, _):
    return datos.rutas()


def repetidas(r, _):
    return datos.repetidas()


def detalle(r, _):
    d = datos.detalle(r.path_params["id"])
    if not d:
        raise Fallo(404, "No existe")
    return d


def ocultas(r, _):
    return datos.ocultas()


# --- importar ficheros --------------------------------------------------------------
def importar_nueva(r, d):
    return subida.nueva(d.get("nombre"), d.get("tam"))


async def importar_trozo(r):
    crudo = bytearray()
    async for t in r.stream():
        crudo += t
        if len(crudo) > subida.TROZO:
            return JSONResponse({"error": "Demasiado grande"}, 413)
    try:
        pos = int(r.query_params.get("pos", ""))
        return JSONResponse(await run_in_threadpool(subida.trozo, r.query_params.get("id"), pos, bytes(crudo)))
    except (NoSirve, ValueError) as e:
        return JSONResponse({"error": str(e) if isinstance(e, NoSirve) else "Petición no válida"}, 400)


def importar_empezar(r, d):
    clave = d.get("clave")
    subida.empezar(d.get("id"), clave[:256] if isinstance(clave, str) and clave else None)


def importar_cancelar(r, _):
    subida.cancelar()


def importar_estado(r, _):
    return subida.estado()


def sincronizar(r, _):
    sincro.pedir_ya()


async def estatico(r):
    f = ESTATICOS[r.url.path]
    return FileResponse(WEB / f, headers={"Cache-Control": "no-cache"})


class Salud:
    """/salud contesta con cualquier Host, para que un vigilante pueda mirar por IP. No dice nada más que «bien»."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        vale = scope["type"] == "http" and scope["path"] == "/salud" and scope["method"] in ("GET", "HEAD")
        await (Response("bien", media_type="text/plain", headers=CABECERAS) if vale else self.app)(scope, receive, send)


def crear():
    bd.preparar()
    conexiones.aplicar()
    subida.limpiar()
    privacidad.limpiar()
    acceso.limpiar()
    R = lambda ruta, f, metodo="GET": Route(ruta, api(f), methods=[metodo])
    return Starlette(routes=[
        *(Route(p, estatico) for p in ESTATICOS),
        R("/acceso", entrar, "POST"), R("/acceso/primera", primera, "POST"), R("/api/conectar", conectar, "POST"), R("/acceso/opciones", opciones), R("/acceso/github", github),
        R("/acceso/github/vuelta", github_vuelta), R("/salir", salir, "POST"),
        R("/strava/conectar", strava_ida), R("/strava/vuelta", strava_vuelta),
        R("/api/datos", todo), R("/api/rutas", rutas), R("/api/repetidas", repetidas), R("/api/actividad/{id}", detalle), R("/api/ocultas", ocultas),
        R("/api/mis-datos", mis_datos), R("/api/borrar", borrar, "POST"),
        R("/api/correccion", lambda r, d: cambios.corregir(d), "POST"), R("/api/ajustes", lambda r, d: cambios.ajustar(d), "POST"),
        R("/api/rodillo", lambda r, d: cambios.rodillo(d), "POST"),
        R("/api/importar", importar_estado), R("/api/importar/nueva", importar_nueva, "POST"),
        Route("/api/importar/trozo", importar_trozo, methods=["POST"]), R("/api/importar/empezar", importar_empezar, "POST"),
        R("/api/importar/cancelar", importar_cancelar, "POST"),
        R("/api/sincronizar", sincronizar, "POST"), R("/api/seguridad", seguridad),
        R("/api/seguridad/codigo", codigo_nuevo, "POST"), R("/api/seguridad/activar", codigo_activar, "POST"),
        R("/api/seguridad/cerrar-otras", cerrar_otras, "POST"),
    ], middleware=[Middleware(Salud), Middleware(TrustedHostMiddleware, allowed_hosts=[config.HOST, "127.0.0.1"]),
                   Middleware(GZipMiddleware, minimum_size=1000), Middleware(Portero)])


