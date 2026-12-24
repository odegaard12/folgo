"""Hevy: series de cada ejercicio, con peso, repeticiones o segundos."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from .. import bd, config
from . import pedir


def activa():
    return bool(config.HEVY_CLAVE)


def _get(pagina, tam=10, clave=None):
    return pedir("https://api.hevyapp.com/v1/workouts", {"page": pagina, "pageSize": tam},
                 {"api-key": clave or config.HEVY_CLAVE})[0]


def probar(clave):
    """Falla si la clave no vale."""
    _get(1, 1, clave)


def sincronizar(completa=False):
    filas, sesiones, p = [], [], 1
    while True:
        d = _get(p)
        for w in d.get("workouts", []):
            sesiones.append((w["id"],))
            dia = datetime.fromisoformat(w["start_time"].replace("Z", "+00:00")).astimezone(ZoneInfo(config.ZONA)).date()
            juntas = {}                        # el mismo ejercicio puede salir dos veces en una sesión
            for e in w["exercises"]:
                juntas.setdefault(e["title"], []).extend(
                    (s.get("weight_kg") or 0, s.get("reps") or 0, s.get("duration_seconds") or 0)
                    for s in e["sets"] if s.get("type") != "warmup")
            for titulo, ss in juntas.items():
                if any(map(any, ss)):          # sin peso también cuenta: planchas, isométricos, dominadas
                    filas.append((w["id"], dia.isoformat(), titulo, *max(ss)[:2], sum(a * b for a, b, _ in ss),
                                  max(s[2] for s in ss), json.dumps(ss)))
        if not completa or p >= d.get("page_count", 1):
            break
        p += 1
    with bd.abrir() as c:
        if completa and sesiones:              # lo borrado o cambiado en Hevy también cambia aquí
            c.execute("DELETE FROM fuerza")
        else:
            c.executemany("DELETE FROM fuerza WHERE sesion=?", sesiones)
        c.executemany("INSERT OR REPLACE INTO fuerza(sesion,dia,ejercicio,peso,reps,volumen,seg,series) "
                      "VALUES(?,?,?,?,?,?,?,?)", filas)
    return len(sesiones)
