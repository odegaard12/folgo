"""Claves de las fuentes puestas desde la web. Las del fichero .env mandan y no se pueden cambiar desde aquí."""
import re

from . import bd, config
from .fuentes import Limite, SinPermiso, hevy, intervals, strava

CAMPOS = {"strava": {"id": "STRAVA_ID", "secreto": "STRAVA_SECRETO"},
          "intervals": {"clave": "INTERVALS_CLAVE"}, "hevy": {"clave": "HEVY_CLAVE"}}
NOMBRE = {"strava": "Strava", "intervals": "intervals.icu", "hevy": "Hevy"}
DEL_SERVIDOR = {f for f, cs in CAMPOS.items() if any(getattr(config, a) for a in cs.values())}


class NoVale(Exception):
    """El mensaje es para enseñarlo tal cual."""


def aplicar():
    g = bd.leer("claves", {})
    for f, cs in CAMPOS.items():
        if f not in DEL_SERVIDOR:
            for k, a in cs.items():
                setattr(config, a, g.get(f, {}).get(k, ""))


def estado():
    """De dónde sale cada clave. Nunca la clave."""
    g = bd.leer("claves", {})
    return {f: "servidor" if f in DEL_SERVIDOR else "web" if f in g else None for f in CAMPOS}


def _comprobar(fuente, v):
    if fuente == "strava":     # su clave solo se puede comprobar al autorizar en strava.com
        if not re.fullmatch(r"\d{1,12}", v["id"]) or not re.fullmatch(r"[0-9a-f]{40}", v["secreto"]):
            raise NoVale("El identificador es un número y el secreto tiene 40 letras y números. Mira que no falte nada.")
        return
    try:
        {"intervals": intervals, "hevy": hevy}[fuente].probar(v["clave"])
    except SinPermiso:
        raise NoVale("Esa clave no vale. Cópiala otra vez entera.") from None
    except (Limite, RuntimeError, OSError, ValueError):
        raise NoVale("No he podido comprobar la clave: el servicio no responde. Prueba en un rato.") from None


def guardar(fuente, valores):
    if fuente not in CAMPOS or fuente in DEL_SERVIDOR:
        raise NoVale("Esa fuente se configura en el fichero .env del servidor.")
    v = {k: str(valores.get(k) or "").strip() for k in CAMPOS[fuente]}
    if not all(re.fullmatch(r"[\x21-\x7e]{1,200}", x) for x in v.values()):
        raise NoVale("Falta la clave o tiene espacios por medio.")
    _comprobar(fuente, v)
    bd.guardar("claves", {**bd.leer("claves", {}), fuente: v})
    if fuente == "strava":
        bd.guardar("strava_refresco", None)      # el permiso anterior era de otra aplicación
    aplicar()


def quitar(fuente):
    """Deja de pedir datos. Lo ya guardado se queda. Devuelve un aviso si en Strava hay que quitar el permiso a mano."""
    if fuente not in CAMPOS or fuente in DEL_SERVIDOR:
        raise NoVale("Esa fuente se configura en el fichero .env del servidor.")
    aviso = None
    if fuente == "strava" and bd.leer("strava_refresco"):
        try:
            strava.revocar()
        except (SinPermiso, Limite, RuntimeError, OSError, ValueError):
            aviso = "Strava no ha contestado. Quita el permiso en strava.com/settings/apps."
    bd.guardar("claves", {k: v for k, v in bd.leer("claves", {}).items() if k != fuente})
    if fuente == "strava":
        bd.guardar("strava_refresco", None)
    olvidar_estado(fuente)
    aplicar()
    return aviso


def olvidar_estado(fuente):
    """Sin esto diría «Al día» estando desconectada, y al volver a conectarla no bajaría el historial entero."""
    bd.guardar("estado", {k: v for k, v in bd.leer("estado", {}).items() if k != fuente})
