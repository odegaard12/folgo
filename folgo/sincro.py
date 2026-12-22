"""Ciclo de sincronización: cada fuente por separado, para que el fallo de una no pare las demás."""
import logging
import threading
import time

from . import bd, config, unir
from .fuentes import Limite, SinPermiso, hevy, intervals, strava

log = logging.getLogger("folgo")
FUENTES = {"strava": strava, "intervals": intervals, "hevy": hevy}
_turno = threading.Lock()
_ya = threading.Event()


def ciclo():
    with _turno:
        estado = bd.leer("estado", {})
        for nombre, f in FUENTES.items():
            if not f.activa():
                estado.pop(nombre, None)
                continue
            e, ahora = estado.setdefault(nombre, {}), int(time.time())
            completa = ahora - e.get("completa", 0) > 86400  # una pasada entera al día recoge ediciones y borrados
            try:
                f.sincronizar(completa)
                e.update(bien=ahora, error=None)
                if completa:
                    e["completa"] = ahora
            except SinPermiso:
                e["error"] = "La clave no vale o ha caducado"
            except Limite:
                e["error"] = "Límite de peticiones; se reintenta en el próximo ciclo"
            except Exception as ex:
                log.exception("sincronizando %s", nombre)
                e["error"] = type(ex).__name__
        n, u = unir.recalcular()
        bd.guardar("estado", estado)
        log.info("%s registros -> %s actividades", n, u)


def trabajando():
    return _turno.locked() or _ya.is_set()


def pedir_ya():
    _ya.set()


def bucle():
    while True:
        try:
            ciclo()
        except Exception:
            log.exception("ciclo")
        _ya.wait(config.CADA)
        _ya.clear()


def arrancar():
    threading.Thread(target=bucle, daemon=True, name="sincro").start()
