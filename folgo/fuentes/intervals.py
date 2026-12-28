"""intervals.icu: actividades, carga y bienestar."""
import base64
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .. import bd, config
from . import pedir, utc

API = "https://intervals.icu/api/v1"


def activa():
    return bool(config.INTERVALS_CLAVE)


def _get(ruta, clave=None, manda=None, **p):
    cab = {"Authorization": "Basic " + base64.b64encode(f"API_KEY:{clave or config.INTERVALS_CLAVE}".encode()).decode()}
    return pedir(API + ruta, p, cab, **({"manda": manda} if manda else {}))[0]


def probar(clave):
    """Falla si la clave no vale."""
    _get(f"/athlete/{config.INTERVALS_ATLETA}", clave)


def _bici():
    ajustes = (_get(f"/athlete/{config.INTERVALS_ATLETA}") or {}).get("sportSettings") or []
    return next((s for s in ajustes if "Ride" in (s.get("types") or ())), {})


def ftp():
    """El de bici que tiene allí: de él salen los vatios de cada entreno."""
    s = _bici()
    return s.get("indoor_ftp") or s.get("ftp")


def poner_ftp(w):
    """Solo ese número, y en la casilla que manda allí: la de interior si la usa."""
    _get(f"/athlete/{config.INTERVALS_ATLETA}/sport-settings/Ride", manda=("PUT", {"indoor_ftp" if _bici().get("indoor_ftp") else "ftp": w}), recalcHrZones="false")


def crear(entrenos):
    """Los pone en el calendario y devuelve lo creado, en el mismo orden."""
    return _get(f"/athlete/{config.INTERVALS_ATLETA}/events/bulk", manda=("POST", entrenos), upsertOnUid="false", updatePlanApplied="false")


def borrar(ids):
    """Los que ya no existan se pasan por alto."""
    _get(f"/athlete/{config.INTERVALS_ATLETA}/events/bulk-delete", manda=("PUT", [{"id": i} for i in ids]))


def fila(a):
    seg = a.get("moving_time") or a.get("elapsed_time") or 0
    return {"fuente": "intervals", "id": str(a["id"]), "inicio": a["start_date_local"][:19], "nombre": a.get("name"),
            "deporte": a.get("type") or "Workout", "seg": seg, "total": a.get("elapsed_time") or seg,
            "km": round((a.get("distance") or 0) / 1000, 3) or None, "desnivel": a.get("total_elevation_gain") or None,
            "kcal": round(a.get("calories") or 0) or None, "pulso": round(a.get("average_heartrate") or 0) or None,
            "pulso_max": round(a.get("max_heartrate") or 0) or None, "carga": a.get("icu_training_load") or None,
            "aparato": a.get("device_name"), "utc": utc(a.get("start_date"))}


def sincronizar(completa=False):
    hoy = datetime.now(ZoneInfo(config.ZONA)).date()       # el contenedor va en UTC
    desde = "2010-01-01" if completa else (hoy - timedelta(days=21)).isoformat()
    rango = {"oldest": desde, "newest": hoy.isoformat()}
    # lo que intervals recibe de Strava llega vacío (Strava no deja reenviarlo): eso ya entra por Strava
    acts = [fila(a) for a in _get(f"/athlete/{config.INTERVALS_ATLETA}/activities", **rango)
            if a.get("start_date_local") and a.get("type") and a.get("source") != "STRAVA"]
    fuera = bd.recortadas("intervals", acts)
    bd.guardar_origen(acts)
    with bd.abrir() as c:
        c.executemany("DELETE FROM detalle WHERE fuente='intervals' AND id=?", [(i,) for i in fuera])
    if completa and acts:    # lo borrado allí también se borra aquí, sin pasar de lo más viejo que ha contestado
        vale, desde = {a["id"] for a in acts}, min(a["inicio"] for a in acts)
        with bd.abrir() as c:
            idas = [(r[0],) for r in c.execute("SELECT id FROM origen WHERE fuente='intervals' AND inicio>=?", (desde,)) if r[0] not in vale]
            for t in ("origen", "detalle"):
                c.executemany(f"DELETE FROM {t} WHERE fuente='intervals' AND id=?", idas)
    bd.guardar_bienestar([
        {"dia": w["id"], "sueno": w.get("sleepSecs") or None, "ligero": w.get("LightSleep"), "profundo": w.get("DeepSleep"),
         "rem": w.get("REMSleep"), "reposo": w.get("restingHR"), "hrv": w.get("hrv"), "pasos": w.get("steps"),
         "peso": w.get("weight"), "fondo": w.get("ctl"), "fatiga": w.get("atl")}
        for w in _get(f"/athlete/{config.INTERVALS_ATLETA}/wellness", **rango)])
    return len(acts)


def series(i):
    if not re.fullmatch(r"i?\d+", i):
        raise ValueError("identificador no válido")
    d = _get(f"/activity/{i}/streams.json", types="time,distance,latlng,altitude,heartrate,velocity_smooth,cadence,watts")
    out = {}
    for s in d:
        if s["type"] == "latlng" and s.get("data2"):
            out["latlng"] = [[a, b] for a, b in zip(s["data"], s["data2"])]
        else:
            out[s["type"]] = s["data"]
    return out
