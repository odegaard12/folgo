"""Hevy: peso, repeticiones y volumen de cada ejercicio."""
from datetime import datetime
from zoneinfo import ZoneInfo

from .. import bd, config
from . import pedir


def activa():
    return bool(config.HEVY_CLAVE)


def sincronizar(completa=False):
    filas, p, n = [], 1, 0
    while True:
        d, _ = pedir("https://api.hevyapp.com/v1/workouts", {"page": p, "pageSize": 10}, {"api-key": config.HEVY_CLAVE})
        for w in d.get("workouts", []):
            n += 1
            dia = datetime.fromisoformat(w["start_time"].replace("Z", "+00:00")).astimezone(ZoneInfo(config.ZONA)).date()
            for e in w["exercises"]:
                ss = [(s.get("weight_kg") or 0, s.get("reps") or 0) for s in e["sets"] if s.get("type") != "warmup"]
                if ss and max(ss)[0] > 0:
                    filas.append((w["id"], dia.isoformat(), e["title"], *max(ss), sum(a * b for a, b in ss)))
        if not completa or p >= d.get("page_count", 1):
            break
        p += 1
    with bd.abrir() as c:
        c.executemany("INSERT OR REPLACE INTO fuerza VALUES(?,?,?,?,?,?)", filas)
    return n
