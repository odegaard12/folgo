"""Subida por trozos (los proxys no dejan pasar ficheros grandes de una vez) e importación en segundo plano."""
import logging
import re
import secrets
import shutil
import sqlite3
import threading
import time

from . import bd, config, unir
from .fuentes import archivos

log = logging.getLogger("folgo")
TROZO = 8 * 2**20
_cerrojo = threading.Lock()
_estado = {"fase": "nada"}
_actual = {}


def _fichero():
    return config.DATOS / "subida.tmp"


def estado():
    with _cerrojo:
        return {**_estado, "ultima": bd.leer("importacion")}


def nueva(nombre, tam):
    if not isinstance(nombre, str) or not isinstance(tam, int) or isinstance(tam, bool) or tam <= 0:
        raise archivos.NoSirve("Petición no válida")
    if tam > config.MAX_SUBIDA:
        raise archivos.NoSirve(f"Pasa del máximo, {config.MAX_SUBIDA // 2**20} MB. Para algo así, impórtalo desde el servidor.")
    if not re.search(r"\.(zip|fit|tcx|gpx|csv|json|gz)$", nombre.lower()):
        raise archivos.NoSirve("Ese tipo de fichero no lo sé leer.")
    config.DATOS.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(config.DATOS).free < tam * 1.5 + 200 * 2**20:
        raise archivos.NoSirve("No queda sitio en el disco del servidor.")
    with _cerrojo:
        if _estado["fase"] == "leyendo":
            raise archivos.NoSirve("Ya hay una importación en marcha.")
        _actual.clear()
        _actual.update(id=secrets.token_urlsafe(16), nombre=nombre[-200:], tam=tam, pos=0)
        _fichero().write_bytes(b"")
        _estado.clear()
        _estado.update(fase="subiendo")
        return {"id": _actual["id"], "trozo": TROZO}


def trozo(i, pos, datos):
    with _cerrojo:
        if not i or i != _actual.get("id") or _estado["fase"] != "subiendo" or pos != _actual["pos"] \
                or pos + len(datos) > _actual["tam"]:
            raise archivos.NoSirve("La subida se ha cortado. Empieza de nuevo.")
        with open(_fichero(), "ab") as f:
            f.write(datos)
        _actual["pos"] += len(datos)
        return {"pos": _actual["pos"]}


def empezar(i, clave):
    with _cerrojo:
        if not i or i != _actual.get("id") or _actual["pos"] != _actual["tam"] or _estado["fase"] not in ("subiendo", "clave"):
            raise archivos.NoSirve("La subida se ha cortado. Empieza de nuevo.")
        _estado.clear()
        _estado.update(fase="leyendo", leidos=0)
    threading.Thread(target=leer, args=(_actual["nombre"], clave), daemon=True, name="importar").start()


def cancelar():
    with _cerrojo:
        if _estado["fase"] in ("subiendo", "clave"):
            _estado.clear()
            _estado.update(fase="nada")
            limpiar()


def leer(nombre, clave, ruta=None, avisa=lambda leidos: None):
    def cuenta(r):
        _estado.update(leidos=r["leidos"])
        avisa(r["leidos"])

    fin = {}
    try:
        r = archivos.importar(ruta or _fichero(), nombre, clave, avisa=cuenta)
        antes = len(bd.leer("sueltas", []))
        r["total"] = unir.recalcular()[1]
        r["fuera"] = max(0, len(bd.leer("sueltas", [])) - antes)
        fin = {"fase": "hecho", **r}
        bd.guardar("importacion", {"cuando": int(time.time()), "nombre": nombre, **r})
    except archivos.ClaveMala:           # el fichero se guarda: solo hay que volver a escribir la clave
        fin = {"fase": "clave", "mala": bool(clave)}
    except archivos.NoSirve as e:
        fin = {"fase": "error", "error": str(e)}
    except sqlite3.OperationalError:
        log.error("importando: la base está ocupada o no queda sitio")
        fin = {"fase": "error", "error": "No se ha podido guardar todo: puede que falte sitio en el disco. Vuelve a subirlo y seguirá, sin repetir nada."}
    except Exception as e:
        log.error("importando: %s", type(e).__name__)      # sin traza: podría llevar datos del fichero
        fin = {"fase": "error", "error": "No he podido leer ese fichero."}
    if fin["fase"] == "error":
        try:
            unir.recalcular()            # lo que entró antes del fallo ya está guardado: que se vea
        except Exception as e:           # si esto también falla, que no se quede «leyendo» para siempre
            log.error("recalculando tras importar: %s", type(e).__name__)
    with _cerrojo:
        _estado.clear()
        _estado.update(fin)
        if fin["fase"] != "clave":
            limpiar()


def limpiar():
    """Lo subido se borra siempre: solo queda lo que se ha importado."""
    _actual.clear()
    _fichero().unlink(missing_ok=True)
