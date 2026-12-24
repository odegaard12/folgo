"""Ciclo de sincronización: cada fuente por separado, para que el fallo de una no pare las demás."""
import logging
import threading
import time
from contextlib import contextmanager

from . import acceso, bd, config, unir
from .fuentes import Limite, SinPermiso, hevy, intervals, strava

log = logging.getLogger("folgo")
FUENTES = {"strava": strava, "intervals": intervals, "hevy": hevy}
_turno = threading.Lock()
_ya = threading.Event()


def ciclo():
    with _turno:
        estado = bd.leer("estado", {})
        habia = set(estado)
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
            except (RuntimeError, OSError) as ex:      # fallo del servicio o de la red: no hay nada que arreglar aquí
                log.warning("sincronizando %s: %s", nombre, ex)
                e["error"] = "No responde bien; se reintenta solo"
            except Exception:
                log.exception("sincronizando %s", nombre)
                e["error"] = "Fallo inesperado; mira los registros del servidor"
        n, u = unir.recalcular()
        hay = bd.leer("estado", {})       # lo desconectado mientras tanto se queda olvidado
        bd.guardar("estado", {n: e for n, e in estado.items() if n not in habia or n in hay})
        log.info("%s registros -> %s actividades", n, u)


@contextmanager
def parada():
    """Mientras dura, no entra nada nuevo. Falso si la sincronización en marcha no acaba a tiempo."""
    tengo = _turno.acquire(timeout=20)
    try:
        yield tengo
    finally:
        if tengo:
            _turno.release()


def trabajando():
    return _turno.locked() or _ya.is_set()


def pedir_ya():
    _ya.set()


def bucle():
    while True:
        try:
            acceso.limpiar()
            ciclo()
        except Exception:
            log.exception("ciclo")
        try:
            with _turno:               # ni a medias de una sincronización ni de un borrado
                bd.copia_del_dia()
        except Exception:
            log.exception("copia del día")
        _ya.wait(config.CADA)
        _ya.clear()


def arrancar():
    threading.Thread(target=bucle, daemon=True, name="sincro").start()
