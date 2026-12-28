"""Folgo dentro del navegador: el mismo código, sin servidor. Los datos no salen del aparato de quien lo usa.

La página pública solo entrega ficheros. Python corre en la pestaña (Pyodide), la base se guarda en el navegador y las
peticiones a intervals.icu y Hevy van directas, con la clave de cada uno. Strava no se puede: exige un secreto de servidor.
"""
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import tempfile
import types
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urlencode

# Todo se sirve desde la propia página y con la huella fijada: ni terceros ni sorpresas.
PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/"
PIEZAS = {
    PYODIDE + "pyodide.mjs":
        "1bb8cc14f9405aaa7cd4e00c12edd0a8539de9cc026618d6ee5a9663f367dc70",
    PYODIDE + "pyodide.asm.mjs":
        "22514b8be6980e28a02c8b1d6387ce8dfe666fc4edf8d547cff5dce29ff4d972",
    PYODIDE + "pyodide.asm.wasm":
        "e14d49ceca9b4a0e274ea918f3a898de2d3880b6e5573a6cfe1a2267ecc70329",
    PYODIDE + "python_stdlib.zip":
        "2bd3394a145bfbbe5bbc9d9d6ab9136abbb986c6fef6c142b3a2962227aa5c28",
    PYODIDE + "pyodide-lock.json":
        "5dc2fc119108bc148c7457dc86e7675b5c87e1cafd420b9c34c1eaef7b36c010",
    PYODIDE + "tzdata-2025.3-py2.py3-none-any.whl":
        "9ce669f4f075843c7ff6a3f3dc306ebafa504717ec7beb6aa2233693722ddcfc",
    PYODIDE + "pycryptodome-3.23.0-cp37-abi3-pyemscripten_2026_0_wasm32.whl":
        "67b86abb0de02dceebf422d10fc6e0e3754aea08626d1957e6fe69b75cbf644d",
    "https://files.pythonhosted.org/packages/1e/9a/db7b20df854ea3a7f25ee9d7bc31ff3ecce085843bcf4c06bd9c1dcc34e0/"
    "pyzipper-0.4.0-py3-none-any.whl":
        "aa7b8a0fe741d67aac36ead85f6e735af107b72f84e0775f2ed565fc0d3a2f02",
}
POLITICA = ("default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
            "img-src 'self' data: blob: https://tile.openstreetmap.org; object-src 'none'; base-uri 'none'; form-action 'none'")
FUERA = {"app.py", "__main__.py", "demo.py", "navegador.py"}      # no hacen falta en la pestaña (navegador.py va aparte)


# --- en la pestaña ----------------------------------------------------------------
def _pedir(url, parametros=None, cabeceras=None, datos=None, manda=None):
    from js import XMLHttpRequest

    from .fuentes import Limite, SinPermiso
    x = XMLHttpRequest.new()
    x.open(manda[0] if manda else "GET", url + ("?" + urlencode(parametros) if parametros else ""), False)
    for k, v in {"Accept": "application/json", **({"Content-Type": "application/json"} if manda else {}), **(cabeceras or {})}.items():
        x.setRequestHeader(k, v)
    try:
        x.send(json.dumps(manda[1])) if manda else x.send()
    except Exception:
        raise OSError("sin conexión") from None
    if x.status in (401, 403):
        raise SinPermiso(str(x.status))
    if x.status == 429:
        raise Limite("429")
    if not 200 <= x.status < 300:
        raise RuntimeError(f"HTTP {x.status}")
    return json.loads(x.responseText) if x.responseText.strip() else None, None


class _Zip(zipfile.ZipFile):
    """El zip normal ve el cifrado AES como una compresión desconocida (99): así se entiende que lo que falta es la clave."""
    def __init__(self, *a):
        super().__init__(*a)
        for i in self.filelist:
            if i.compress_type == 99:
                i.compress_type = 8


def arrancar(carpeta, zona):
    # leer zips con clave AES pide una pieza de 1 MB: solo se baja si alguien trae uno
    if "pyzipper" not in sys.modules:
        z = types.ModuleType("pyzipper")
        z.AESZipFile, z.BadZipFile = _Zip, zipfile.BadZipFile
        sys.modules["pyzipper"] = z
    from zoneinfo import ZoneInfo

    from . import bd, conexiones, config
    from .fuentes import hevy, intervals
    config.DATOS = Path(carpeta)
    try:
        ZoneInfo(zona)
        config.ZONA = zona
    except Exception:
        pass                              # zona desconocida: se queda la de siempre
    intervals.pedir = hevy.pedir = _pedir
    for p in config.DATOS.glob("nueva.db*"):
        p.unlink()
    bd.preparar()
    conexiones.aplicar()


def con_clave():
    """pyzipper busca Cryptodome; aquí la misma biblioteca se llama Crypto."""
    import importlib
    for m in ("", ".Cipher", ".Cipher.AES", ".Hash", ".Hash.HMAC", ".Hash.SHA1", ".Protocol", ".Protocol.KDF", ".Util",
              ".Util.Counter", ".Random"):
        sys.modules["Cryptodome" + m] = importlib.import_module("Crypto" + m)
    sys.modules.pop("pyzipper", None)
    from .fuentes import archivos
    archivos.pyzipper = importlib.import_module("pyzipper")


def _conectar(d):
    from . import conexiones
    if d.get("fuente") not in ("intervals", "hevy"):
        raise conexiones.NoVale("Aquí Strava se trae con su zip.")
    v = d.get("valores")
    if v is None:
        conexiones.quitar(d["fuente"])
    else:
        conexiones.guardar(d["fuente"], v)


def _rutas():
    from . import bd, cambios, conexiones, datos, privacidad, sincro
    return {
        "GET /api/datos": lambda d: {**datos.todo(), "conexiones": conexiones.estado(), "trabajando": False, "navegador": True},
        "GET /api/rutas": lambda d: datos.rutas(),
        "GET /api/repetidas": lambda d: datos.repetidas(),
        "GET /api/ocultas": lambda d: datos.ocultas(),
        "GET /api/seguridad": lambda d: {"sesiones": [], "codigo": False, "clave": False, "github": False},
        "GET /api/importar": lambda d: {"fase": "nada", "ultima": bd.leer("importacion")},
        "POST /api/correccion": cambios.corregir,
        "POST /api/ajustes": cambios.ajustar,
        "POST /api/rodillo": cambios.rodillo,
        "POST /api/conectar": _conectar,
        "POST /api/sincronizar": lambda d: sincro.ciclo(),
        "POST /api/borrar": lambda d: {"bien": True, "aviso": privacidad.borrar(d.get("que"))},
    }


def responder(orden, cuerpo="{}"):
    """Lo mismo que contestaría el servidor: [código, JSON]."""
    from . import cambios, conexiones, datos, privacidad
    codigo, r = 200, None
    try:
        if orden.startswith("GET /api/actividad/"):
            r = datos.detalle(orden[19:])
            if not r:
                raise cambios.Fallo(404, "No existe")
        elif f := _rutas().get(orden):
            r = f(json.loads(cuerpo))
        else:
            raise cambios.Fallo(404, "Eso solo está en la versión con servidor.")
    except cambios.Fallo as e:
        codigo, r = e.codigo, {"error": e.texto}
    except (conexiones.NoVale, privacidad.NoSePuede) as e:
        codigo, r = 400, {"error": str(e)}
    return [codigo, json.dumps(r if r is not None else {"bien": True}, ensure_ascii=False)]


def importar(ruta, nombre, clave, avisa):
    from . import subida
    subida.leer(nombre, clave or None, ruta, avisa)
    return json.dumps(subida.estado(), ensure_ascii=False)


def zip_con_todo():
    from . import privacidad
    return privacidad.exportar()


def copia():
    from . import bd
    return str(bd.copia())


def recuperar(ruta):
    """Cambia la base por una copia. Devuelve el error, o nada si ha ido bien.

    El fichero no se usa tal cual: sus datos pasan a una base nueva y se prueba entera aparte. Así no entra nada que no
    sean datos y, si la copia está mal, lo que había no se toca."""
    from . import bd, conexiones, config, datos, unir
    casa, taller = config.DATOS, Path(tempfile.mkdtemp())
    config.DATOS = taller
    try:
        bd.preparar()
        # así se abre también el folgo.db de un servidor, que pide otro fichero al lado para poder leerlo
        vieja = sqlite3.connect(Path(ruta).absolute().as_uri() + "?immutable=1", uri=True)
        try:
            vieja.execute("PRAGMA trusted_schema=OFF")
            tablas = {n for n, in vieja.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            with bd.abrir() as c:
                for x in re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", bd.ESQUEMA):
                    if x in ("sesion", "intento"):      # la entrada de un servidor aquí no sirve
                        continue
                    if x not in tablas:
                        raise sqlite3.DatabaseError(x)
                    hay = {f[1] for f in vieja.execute(f"PRAGMA table_info({x})")}
                    son = [f["name"] for f in c.execute(f"PRAGMA table_info({x})") if f["name"] in hay]
                    c.executemany(f"INSERT INTO {x}({','.join(son)}) VALUES({','.join('?' * len(son))})",
                                  vieja.execute(f"SELECT {','.join(son)} FROM {x}"))
                c.execute("DELETE FROM ajuste WHERE clave IN ('clave','totp','totp_nuevo','strava_refresco')")
        finally:
            vieja.close()
        bd.guardar("claves", {k: v for k, v in bd.leer("claves", {}).items() if k != "strava"})
        unir.recalcular()
        json.dumps(datos.todo())      # que además se pueda enseñar
        shutil.copyfile(bd.copia(), casa / "nueva.db")
    except Exception:      # venga como venga de mal, la respuesta es la misma y no se ha cambiado nada
        (casa / "nueva.db").unlink(missing_ok=True)
        return "Ese fichero no es una copia de Folgo o está estropeado. No se ha cambiado nada."
    finally:
        config.DATOS = casa
        shutil.rmtree(taller, ignore_errors=True)
    for f in ("folgo.db-wal", "folgo.db-shm"):      # lo pendiente de la base vieja no puede caer sobre la nueva
        (casa / f).unlink(missing_ok=True)
    (casa / "nueva.db").replace(casa / "folgo.db")
    bd.preparar()
    conexiones.aplicar()
    return None


# --- al publicar ------------------------------------------------------------------
def web(ruta, piezas=None):
    """Prepara la carpeta que se publica. `piezas` es una carpeta donde ya estén bajadas."""
    from .demo import pagina
    d, aqui = Path(ruta), Path(__file__).parent
    pagina(d, "navegador", "local.js")
    p = d / "index.html"
    h = p.read_text("utf-8").replace("<title>", f'<meta http-equiv="Content-Security-Policy" content="{POLITICA}">\n<title>', 1)
    p.write_text(h.replace("Cargando tus datos", "Preparando Folgo. La primera vez puede tardar medio minuto"), "utf-8")
    for f in ("local.js", "motor.js", "sw.js", "folgo.webmanifest"):
        shutil.copy(aqui / "web_navegador" / f, d / f)
    with zipfile.ZipFile(d / "folgo.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted([*aqui.glob("*.py"), *(aqui / "fuentes").glob("*.py")]):
            if p.name not in FUERA or p.name == "navegador.py":
                z.write(p, Path("folgo") / p.relative_to(aqui))
    (d / "py").mkdir(exist_ok=True)
    for url, huella in PIEZAS.items():
        n = url.rsplit("/", 1)[1]
        if piezas:
            b = (Path(piezas) / n).read_bytes()
        else:
            with urllib.request.urlopen(url, timeout=120) as r:
                b = r.read()
        if hashlib.sha256(b).hexdigest() != huella:
            raise SystemExit(f"{n} no es el que tenía que ser.")
        (d / "py" / n).write_bytes(b)
    # para que abra sin conexión desde la primera visita, menos lo que solo piden los zips con clave
    todo = ["./"] + sorted(p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file() and p.name not in ("index.html", "sw.js")
                           and not p.name.startswith(("pycryptodome", "pyzipper")))
    p = d / "sw.js"
    p.write_text(p.read_text("utf-8").replace("TODO = []", "TODO = " + json.dumps(todo)), "utf-8")
