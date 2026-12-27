"""Ficheros descargados a mano: FIT, TCX, GPX y las exportaciones de Huawei, Xiaomi, Zepp, Garmin y Strava.

Todo entra con la fuente «archivo»: completa lo que falta y nunca pisa lo que llega por las API.
"""
import csv
import gzip
import io
import json
import math
import re
import sqlite3
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import PurePosixPath
from zoneinfo import ZoneInfo

import pyzipper

from .. import bd, config
from ..deportes import FAMILIA, GENERICO, familia, simple
from . import fit

MAX_FICHERO = 32 * 2**20       # un entreno larguísimo no pasa de 20 MB
MAX_TABLA = 600 * 2**20        # las exportaciones traen tablas grandes, que se leen por partes
MAX_TOTAL = 6 * 2**30
MAX_ENTRADAS = 60_000
MAX_INDICE = 16 * 2**20       # el índice del zip se carga entero antes de poder contarlo
MAX_XML = 20 * 2**20
MAX_JSON = 12 * 2**20         # ya leído ocupa unas veinte veces más
MAX_LINEA = 2**20
MAX_PUNTOS = 200_000          # dos días grabando cada segundo
PUNTOS = 1200
csv.field_size_limit(32 * 2**20)


class ClaveMala(Exception):
    """El zip está cifrado y la clave falta o no es la buena."""


class NoSirve(Exception):
    """Mensaje que se le puede enseñar a quien sube el fichero."""


# --- utilidades -----------------------------------------------------------------
def _local(utc, desfase=None):
    """Segundos UTC -> «AAAA-MM-DDTHH:MM:SS» en la hora de donde se hizo."""
    d = datetime.fromtimestamp(utc, UTC)
    d = d + timedelta(seconds=desfase) if desfase is not None else d.astimezone(ZoneInfo(config.ZONA))
    return d.strftime("%Y-%m-%dT%H:%M:%S")


def _num(v):
    try:
        v = float(v)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _ent(v):
    v = _num(v)
    return round(v) if v else None


def _metros(a, b):
    p = math.pi / 180
    x = (b[1] - a[1]) * p * math.cos((a[0] + b[0]) / 2 * p)
    return 6371000 * math.hypot(x, (b[0] - a[0]) * p)


def codificar(pts):
    """Polilínea de Google con 5 decimales."""
    sale, antes = [], (0, 0)
    for pt in pts:
        ahora = (round(pt[0] * 1e5), round(pt[1] * 1e5))
        for v, w in zip(ahora, antes):
            d = v - w
            d = ~(d << 1) if d < 0 else d << 1
            while d >= 32:
                sale.append(chr((32 | d & 31) + 63))
                d >>= 5
            sale.append(chr(d + 63))
        antes = ahora
    return "".join(sale)


def _subida(alts):
    """Desnivel positivo sin contar el temblor del altímetro: una subida acaba cuando de verdad se bajan 3 m."""
    total, valle, cima = 0, None, None
    for a in [*alts, -math.inf]:
        if valle is None or a < valle or cima - a >= 3:
            if valle is not None and cima - valle >= 3:
                total += cima - valle
            valle = cima = a
        cima = max(cima, a)
    return round(total) or None


def _actividad(utc, deporte, puntos=(), desfase=None, **k):
    """Fila de «origen» y series. Cada punto: (segundo UTC, lat, lon, altitud, pulso, cadencia, vatios, metros, m/s)."""
    puntos = sorted((p for p in puntos if p[0] and utc - 60 <= p[0] <= utc + 7 * 86400), key=lambda p: p[0])
    gps = [(p[1], p[2]) for p in puntos if p[1] is not None and p[2] is not None]
    alts = [p[3] for p in puntos if p[3] is not None]
    fcs = [p[4] for p in puntos if p[4]]
    total = k.get("total") or (puntos[-1][0] - utc if puntos else None)
    seg, km = k.get("seg") or total, k.get("km")
    if not km and len(gps) > 1:
        km = round(sum(_metros(a, b) for a, b in zip(gps, gps[1:])) / 1000, 3)
    f = {"fuente": "archivo", "id": f"f{int(utc)}", "inicio": _local(utc, desfase), "deporte": deporte,
         "nombre": str(k.get("nombre") or "")[:200] or None, "seg": _ent(seg), "total": _ent(total), "km": round(km, 3) if km else None,
         "desnivel": k.get("desnivel") or _subida(alts), "kcal": _ent(k.get("kcal")),
         "pulso": _ent(k.get("pulso")) or (round(sum(fcs) / len(fcs)) if fcs else None),
         "pulso_max": _ent(k.get("pulso_max")) or (max(fcs) if fcs else None), "aparato": k.get("aparato"), "utc": int(utc),
         "traza": codificar(gps[::max(1, len(gps) // 400)] + gps[-1:]) if len(gps) > 1 else None}
    return f, _series(utc, puntos)


def _series(utc, puntos):
    if len(puntos) < 10:
        return None
    ps = puntos[::max(1, -(-len(puntos) // PUNTOS))]
    s = {"time": [round(p[0] - utc) for p in ps]}
    columnas = {"altitude": lambda p: p[3], "heartrate": lambda p: p[4], "cadence": lambda p: p[5], "watts": lambda p: p[6],
                "distance": lambda p: p[7], "velocity_smooth": lambda p: p[8],
                "latlng": lambda p: [round(p[1], 5), round(p[2], 5)] if p[1] is not None and p[2] is not None else None}
    for nombre, saca in columnas.items():
        vs = [saca(p) for p in ps]
        hay = [v for v in vs if v is not None]
        if len(hay) < len(vs) / 3:
            continue
        ultimo = hay[0]
        for i, v in enumerate(vs):       # los huecos sueltos repiten el último valor
            ultimo = vs[i] = ultimo if v is None else v
        s[nombre] = vs
    if "distance" not in s and "latlng" in s:
        d, s["distance"] = 0, [0]
        for a, b in zip(s["latlng"], s["latlng"][1:]):
            d += _metros(a, b)
            s["distance"].append(round(d, 1))
    if "velocity_smooth" not in s and "distance" in s:
        t, d = s["time"], s["distance"]
        s["velocity_smooth"] = [round((d[min(i + 3, len(d) - 1)] - d[max(i - 3, 0)]) /
                                      max(1, t[min(i + 3, len(t) - 1)] - t[max(i - 3, 0)]), 2) for i in range(len(d))]
    return s


# --- FIT --------------------------------------------------------------------------
FIT_SUB = {(1, 1): "VirtualRun", (1, 3): "TrailRun", (1, 45): "VirtualRun", (2, 5): "VirtualRide", (2, 6): "VirtualRide",
           (2, 8): "MountainBikeRide", (2, 46): "GravelRide", (2, 58): "VirtualRide", (10, 20): "WeightTraining",
           (10, 43): "Yoga", (10, 44): "Pilates", (4, 43): "Yoga", (4, 44): "Pilates", (4, 20): "WeightTraining",
           (64, 84): "Pickleball", (64, 85): "Padel", (64, 94): "Squash", (64, 95): "Badminton"}
FIT_DEPORTE = {1: "Run", 2: "Ride", 5: "Swim", 7: "Soccer", 8: "Tennis", 11: "Walk", 15: "Rowing", 17: "Hike",
               19: "Canoeing", 21: "EBikeRide", 31: "RockClimbing", 37: "StandUpPaddling", 38: "Surfing", 41: "Kayaking",
               62: "HighIntensityIntervalTraining"}


def de_fit(b):
    sesiones, puntos, desfase, tipo = [], [], None, None
    for num, m in fit.leer(b, {0, 18, 20, 34}):
        if num == 0:
            tipo = m.get(0, tipo)
            if tipo not in (None, 4):    # 4 = actividad; los relojes guardan también pulso diario, rutas, ajustes…
                return
        elif num == 18:
            sesiones.append(m)
            if len(sesiones) > 100:
                raise ValueError("demasiadas sesiones")
        elif num == 34 and 5 in m and 253 in m and abs(m[5] - m[253]) <= 14 * 3600:
            desfase = round((m[5] - m[253]) / 900) * 900
        elif num == 20 and 253 in m:
            lat, lon = m.get(0), m.get(1)
            alt, v = m.get(78, m.get(2)), m.get(73, m.get(6))
            puntos.append((m[253] + fit.EPOCA, lat * 180 / 2**31 if lat else None, lon * 180 / 2**31 if lon else None,
                           round(alt / 5 - 500, 1) if alt is not None else None, m.get(3), m.get(4), m.get(7),
                           m[5] / 100 if 5 in m else None, v / 1000 if v is not None else None))
            if len(puntos) > MAX_PUNTOS:
                raise ValueError("demasiados puntos")
    if not sesiones and puntos:
        sesiones = [{2: puntos[0][0] - fit.EPOCA}]
    for s in sesiones:
        if 2 not in s:
            continue
        ini, total = s[2] + fit.EPOCA, s.get(7, 0) / 1000
        suyos = puntos if len(sesiones) == 1 else [p for p in puntos if ini <= p[0] <= ini + total]
        dep = FIT_SUB.get((s.get(5), s.get(6))) or FIT_DEPORTE.get(s.get(5), "Workout")
        yield _actividad(ini, dep, suyos, desfase, seg=s.get(8, 0) / 1000 or None, total=total or None,
                         km=s[9] / 100000 if s.get(9) else None, kcal=s.get(11), pulso=s.get(16), pulso_max=s.get(17),
                         desnivel=s.get(22))


# --- TCX y GPX ----------------------------------------------------------------------
def _iso(t):
    try:
        d = datetime.fromisoformat((t or "").strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=UTC)).timestamp()


def _xml(b):
    # el byte nulo delata UTF-16, donde las definiciones no se verían
    if b"<!DOCTYPE" in b[:4096] or b"<!ENTITY" in b or b"\0" in b[:200]:
        raise ValueError("XML con definiciones")
    if len(b) > MAX_XML or b.count(b"<") - b.count(b"</") > 700_000:      # lo que llena la memoria son los elementos
        raise NoSirve("Ese fichero pesa demasiado para leerlo en TCX o GPX. Tráelo en FIT.")
    raiz = ET.fromstring(b.strip())
    for e in raiz.iter():
        e.tag = e.tag.rsplit("}", 1)[-1]
    return raiz


TCX_DEPORTE = {"Running": "Run", "Biking": "Ride", "Walking": "Walk", "Hiking": "Hike", "Swimming": "Swim"}


def de_tcx(b):
    T = lambda e, r: _num(e.findtext(r))
    for a in _xml(b).iter("Activity"):
        vueltas = a.findall("Lap")
        puntos = []
        for p in a.iter("Trackpoint"):
            v = next((_num(x.text) for x in p.iter("Speed")), None)
            w = next((_ent(x.text) for x in p.iter("Watts")), None)
            puntos.append((_iso(p.findtext("Time")), T(p, "Position/LatitudeDegrees"), T(p, "Position/LongitudeDegrees"),
                           T(p, "AltitudeMeters"), _ent(p.findtext("HeartRateBpm/Value")), _ent(p.findtext("Cadence")), w,
                           T(p, "DistanceMeters"), v))
        ini = next((x for x in [_iso(v.get("StartTime")) for v in vueltas] + [_iso(a.findtext("Id"))] + [p[0] for p in puntos]
                    if x), None)
        if not ini:
            continue
        S = lambda r, vueltas=vueltas: sum(T(v, r) or 0 for v in vueltas) or None
        fc = [(T(v, "AverageHeartRateBpm/Value"), T(v, "TotalTimeSeconds")) for v in vueltas]
        fc = [(p, t) for p, t in fc if p and t]
        yield _actividad(ini, TCX_DEPORTE.get(a.get("Sport"), "Workout"), puntos, seg=S("TotalTimeSeconds"),
                         km=(S("DistanceMeters") or 0) / 1000 or None, kcal=S("Calories"),
                         pulso=sum(p * t for p, t in fc) / sum(t for _, t in fc) if fc else None,
                         pulso_max=max((T(v, "MaximumHeartRateBpm/Value") or 0 for v in vueltas), default=0))


GPX_DEPORTE = (("trail", "TrailRun"), ("run", "Run"), ("carrera", "Run"), ("walk", "Walk"), ("hik", "Hike"),
               ("cycl", "Ride"), ("bik", "Ride"), ("ride", "Ride"), ("swim", "Swim"))


def de_gpx(b):
    raiz = _xml(b)
    for t in raiz.iter("trk"):
        puntos = []
        for p in t.iter("trkpt"):
            E = {e.tag: e.text for e in p.iter()}
            puntos.append((_iso(E.get("time")), _num(p.get("lat")), _num(p.get("lon")), _num(E.get("ele")), _ent(E.get("hr")),
                           _ent(E.get("cad")), _ent(E.get("power")), None, None))
        puntos = sorted((p for p in puntos if p[0]), key=lambda p: p[0])
        if len(puntos) < 2:
            continue                 # una ruta planificada no lleva horas: no es un entreno
        en_marcha = sum(b[0] - a[0] for a, b in zip(puntos, puntos[1:])
                        if 0 < b[0] - a[0] <= 60 and None not in (*a[1:3], *b[1:3]) and _metros(a[1:3], b[1:3]) / (b[0] - a[0]) > .4)
        tipo = (t.findtext("type") or "").lower()
        yield _actividad(puntos[0][0], next((d for c, d in GPX_DEPORTE if c in tipo), "Workout"), puntos,
                         seg=en_marcha or None, nombre=t.findtext("name"))


# --- Xiaomi (Mi Fitness) ---------------------------------------------------------------
MI_DEPORTE = {"outdoor_running": "Run", "indoor_running": "VirtualRun", "trail_running": "TrailRun",
              "outdoor_walking": "Walk", "indoor_walking": "Walk", "outdoor_hiking": "Hike", "mountaineering": "Hike",
              "outdoor_riding": "Ride", "indoor_riding": "VirtualRide", "strength_training": "WeightTraining",
              "high_interval_training": "HighIntensityIntervalTraining", "core_training": "Core", "yoga": "Yoga",
              "pilates": "Pilates", "tennis": "Tennis", "padel": "Padel", "badminton": "Badminton", "squash": "Squash",
              "soccer": "Soccer", "football": "Soccer", "pool_swimming": "Swim", "open_swimming": "Swim", "rowing": "Rowing"}


def _dia(t):
    return datetime.fromtimestamp(int(t), UTC).date().isoformat()


def xiaomi_entrenos(filas):
    for r in filas:
        v = json.loads(r["Value"])
        ini = _num(v.get("start_time"))
        if ini:
            zona = v.get("timezone")     # en cuartos de hora
            yield _actividad(ini, MI_DEPORTE.get(r["Key"], "Workout"), (), zona * 900 if zona is not None else None,
                             seg=v.get("duration"), total=(v.get("end_time") or 0) - ini or None,
                             km=(v.get("distance") or 0) / 1000 or None, kcal=v.get("calories"),
                             pulso=v.get("avg_hrm"), pulso_max=v.get("max_hrm"), aparato="Xiaomi")


def xiaomi_dias(filas):
    for r in filas:
        clave = r.get("Key")
        if r.get("Tag", "daily_report") != "daily_report" or clave not in ("sleep", "steps", "resting_heart_rate", "weight"):
            continue
        v, tabla = json.loads(r["Value"]), "Tag" in r
        if clave == "steps" and tabla:
            yield {"dia": _dia(r["Time"]), "pasos": v.get("steps")}
        elif clave == "sleep" and tabla:
            p, li, re_ = (60 * (v.get(f"sleep_{k}_duration") or 0) for k in ("deep", "light", "rem"))
            if p + li + re_:
                yield {"dia": _dia(r["Time"]), "sueno": p + li + re_, "profundo": p, "ligero": li, "rem": re_}
        elif clave == "resting_heart_rate":
            yield {"dia": _dia(r["Time"]), "reposo": v.get("bpm")}
        elif clave == "weight":
            yield {"dia": _local(int(r["Time"]))[:10], "peso": v.get("weight")}


# --- Zepp (Amazfit) ------------------------------------------------------------------------
ZEPP_DEPORTE = {1: "Run", 6: "Walk", 7: "TrailRun", 8: "VirtualRun", 9: "Ride", 10: "VirtualRide", 14: "Swim", 15: "Swim",
                52: "WeightTraining"}


def zepp_entrenos(filas):
    for r in filas:
        r = {k.split("(")[0].strip(): v for k, v in r.items() if k}
        ini = _iso(re.sub(r"\+0000$", "+00:00", r["startTime"]))
        if ini:
            yield _actividad(ini, ZEPP_DEPORTE.get(_ent(r.get("type")), "Workout"), (), seg=_num(r.get("sportTime")),
                             km=(_num(r.get("distance")) or 0) / 1000 or None, kcal=r.get("calories"), aparato="Zepp")


def zepp_dias(filas):
    for r in filas:
        if "deepSleepTime" in r:
            p, li, re_ = (60 * (_ent(r.get(k)) or 0) for k in ("deepSleepTime", "shallowSleepTime", "REMTime"))
            if p + li + re_:
                yield {"dia": r["date"], "sueno": p + li + re_, "profundo": p, "ligero": li, "rem": re_}
        elif "steps" in r:
            yield {"dia": r["date"], "pasos": _ent(r["steps"])}


# --- Garmin -----------------------------------------------------------------------------------
GARMIN_DEPORTE = (("e_bike", "EBikeRide"), ("virtual_run", "VirtualRun"), ("trail_running", "TrailRun"), ("treadmill", "VirtualRun"), ("indoor_running", "VirtualRun"), ("running", "Run"),
                  ("walking", "Walk"), ("hiking", "Hike"), ("mountain_biking", "MountainBikeRide"), ("gravel", "GravelRide"),
                  ("indoor_cycling", "VirtualRide"), ("virtual_ride", "VirtualRide"), ("cycling", "Ride"), ("biking", "Ride"),
                  ("cyclocross", "Ride"), ("bmx", "Ride"), ("_run", "Run"), ("climbing", "RockClimbing"),
                  ("bouldering", "RockClimbing"), ("swimming", "Swim"),
                  ("strength", "WeightTraining"), ("hiit", "HighIntensityIntervalTraining"), ("yoga", "Yoga"),
                  ("pilates", "Pilates"), ("padel", "Padel"), ("tennis", "Tennis"), ("squash", "Squash"),
                  ("badminton", "Badminton"), ("pickleball", "Pickleball"), ("soccer", "Soccer"), ("rowing", "Rowing"),
                  ("kayaking", "Kayaking"), ("paddleboarding", "StandUpPaddling"), ("surfing", "Surfing"))


def garmin_entrenos(d):
    for bloque in d if isinstance(d, list) else [d]:
        for a in bloque.get("summarizedActivitiesExport", []):
            ini = _num(a.get("startTimeGmt") or a.get("beginTimestamp"))
            if not ini:
                continue
            tipo, local = a.get("activityType") or "", _num(a.get("startTimeLocal"))
            # tiempos en ms, distancias en cm y energía en kJ
            yield _actividad(ini // 1000, next((s for c, s in GARMIN_DEPORTE if c in tipo), "Workout"), (),
                             (local - ini) / 1000 if local else None, nombre=a.get("name"), aparato="Garmin",
                             seg=(a.get("movingDuration") or a.get("duration") or 0) / 1000 or None,
                             total=(a.get("elapsedDuration") or a.get("duration") or 0) / 1000 or None,
                             km=(a.get("distance") or 0) / 100000 or None, kcal=(a.get("calories") or 0) / 4.184 or None,
                             desnivel=round((a.get("elevationGain") or 0) / 100) or None, pulso=a.get("avgHr"),
                             pulso_max=a.get("maxHr"))


def garmin_dias(d):
    for x in d if isinstance(d, list) else []:
        dia = x.get("calendarDate")
        if not isinstance(dia, str):
            continue
        if "deepSleepSeconds" in x:
            p, li, re_ = (x.get(k) or 0 for k in ("deepSleepSeconds", "lightSleepSeconds", "remSleepSeconds"))
            if p + li + re_:
                yield {"dia": dia[:10], "sueno": p + li + re_, "profundo": p, "ligero": li, "rem": re_}
        else:
            yield {"dia": dia[:10], "pasos": x.get("totalSteps"), "reposo": x.get("restingHeartRate")}


# --- Huawei --------------------------------------------------------------------------------------
HUAWEI_DEPORTE = {2: "Hike", 3: "Ride", 4: "Run", 5: "Walk", 101: "VirtualRun", 102: "Swim", 103: "VirtualRide", 104: "Swim",
                  108: "Soccer", 115: "Pilates", 118: "TrailRun", 140: "WeightTraining", 224: "Padel", 145: "Crossfit", 262: "Swim", 282: "Hike"}


def _trozos_json(f):
    """Recorre una lista JSON enorme sin cargarla entera."""
    lee, dec, resto = io.TextIOWrapper(f, "utf-8", errors="replace"), json.JSONDecoder(), ""
    dentro = False
    while True:
        nuevo = lee.read(2**20)
        resto += nuevo
        if not dentro:
            resto = resto.lstrip("\ufeff \r\n\t")
            if resto and resto[0] != "[":
                return
            dentro, resto = bool(resto), resto[1:]
        i = 0
        while True:
            while i < len(resto) and resto[i] in " \r\n\t,":
                i += 1
            if i >= len(resto) or resto[i] == "]":
                break
            try:
                x, i = dec.raw_decode(resto, i)
            except ValueError:
                break
            yield x
        resto = resto[i:]
        if not nuevo or resto[:1] == "]":
            return
        if len(resto) > MAX_JSON:
            raise ValueError("registro demasiado grande")


def _desfase_huawei(a):
    z = re.fullmatch(r"([+-])(\d\d)(\d\d)", str(a.get("timeZone") or ""))
    return (int(z[2]) * 3600 + int(z[3]) * 60) * (-1 if z[1] == "-" else 1) if z else None


HUAWEI_FASE = {"PROFESSIONAL_SLEEP_SHALLOW": "ligero", "PROFESSIONAL_SLEEP_DEEP": "profundo", "PROFESSIONAL_SLEEP_DREAM": "rem"}

HUAWEI_CLAVES = {*HUAWEI_FASE, "PROFESSIONAL_SLEEP_WAKE", "PROFESSIONAL_SLEEP_NOON", "HEART_RATE_VARIABILITY", "RESTING_HEART_RATE",
                 "SPORT_GOAL_ACHIEVEMENT_DATA"}


class HuaweiDias:
    """Huawei da el sueño minuto a minuto y reparte un mismo día entre varios ficheros: se junta todo y se suma al final."""
    def __init__(self):
        self.fases, self.hrv, self.reposo, self.pasos = {}, {}, {}, {}
        self.sirve = False              # si el fichero que se está leyendo trae algo de esto

    def salud(self, x):
        desfase = _desfase_huawei(x) or 0
        for p in x["samplePoints"]:
            clave, ini = p.get("key"), p["startTime"] / 1000
            if clave not in HUAWEI_CLAVES:
                continue
            self.sirve = True
            local = datetime.fromtimestamp(ini + desfase, UTC)
            dia = local.date().isoformat()
            if clave in HUAWEI_FASE:                    # las siestas y los ratos despierto llevan otra clave y no suman
                noche = self.fases.setdefault((local + timedelta(hours=6)).date().isoformat(), {})    # la noche es del día en que te levantas
                for m in range(int(ini // 60), min(int(p["endTime"] / 60000), int(ini // 60) + 1440)):
                    noche[m] = HUAWEI_FASE[clave]
            elif clave == "HEART_RATE_VARIABILITY":
                if 0 < (v := json.loads(p["value"])["heartRateVariabilityRMSSD"]) < 400:
                    self.hrv.setdefault(dia, {})[ini] = v
            elif clave == "RESTING_HEART_RATE":
                if 25 < (v := json.loads(p["value"])["restBpm"]) < 150:
                    self.reposo[dia] = max(self.reposo.get(dia, (0, 0)), (ini, v))      # el último del día es el definitivo
            elif clave == "SPORT_GOAL_ACHIEVEMENT_DATA":
                self._pasos(dia, json.loads(p["value"]).get("stepUserValue"))

    def movimiento(self, x):
        por = {}
        for u in x["sportDataUserData"]:
            por[u.get("deviceCode")] = por.get(u.get("deviceCode"), 0) + sum(_num(q.get("steps")) or 0 for q in u.get("sportBasicInfos") or ())
        d = str(x["recordDay"])
        self._pasos(f"{d[:4]}-{d[4:6]}-{d[6:]}", max(por.values(), default=0))

    def _pasos(self, dia, n):
        self.pasos[dia] = max(self.pasos.get(dia, 0), _num(n) or 0)     # móvil y reloj cuentan los mismos pasos: vale el que más vio

    def dias(self):
        for dia in sorted({*self.fases, *self.hrv, *self.reposo, *self.pasos}):
            f = {"dia": dia, "pasos": self.pasos.get(dia), "reposo": self.reposo.get(dia, (0, None))[1]}
            if len(h := self.hrv.get(dia, ())) >= 5:      # una medida suelta no dice nada del día
                f["hrv"] = sum(h.values()) / len(h)
            if n := list(self.fases.get(dia, {}).values()):
                f |= {"sueno": 60 * len(n), **{k: 60 * n.count(k) for k in ("ligero", "profundo", "rem")}}
            yield f


def huawei_entrenos(registros):
    for a in registros:
        if not isinstance(a, dict) or not _num(a.get("startTime")):
            continue
        resumen = a.get("summaryData")
        if isinstance(resumen, str):
            a = {**json.loads(resumen), **a}
        if a.get("trackType") == 4 and not a.get("avgHeartRate"):
            continue                       # el móvil contando pasos por su cuenta: llega a dar «carreras» de seis horas
        ini = _num(a["startTime"]) / 1000
        desfase = _desfase_huawei(a)
        texto = a.get("detailData") or re.sub(r"^HW_EXT_TRACK_DETAIL@is", "", str(a.get("attribute") or "").split("&&")[0])
        kcal = (_num(a.get("totalCalories")) or 0) / 1000
        yield _actividad(ini, HUAWEI_DEPORTE.get(_ent(a.get("subType") or a.get("sportType")), "Workout"), _hitrack(texto, ini), desfase,
                         seg=(_num(a.get("totalTime")) or 0) / 1000 or None, km=(_num(a.get("totalDistance")) or 0) / 1000 or None,
                         total=((_num(a.get("endTime")) or 0) / 1000 - ini) if a.get("endTime") else None,
                         kcal=kcal or None, aparato="Huawei")


def _hitrack(texto, ini):
    """«tp=lbs;k=0;lat=…;lon=…;t=…» para la posición y «tp=h-r;k=instante;v=pulso» para lo demás."""
    por_t = {}
    for linea in texto.splitlines():
        c = dict(x.split("=", 1) for x in linea.strip().split(";") if "=" in x)
        tipo, t = c.get("tp"), _num(c.get("t") if c.get("tp") == "lbs" else c.get("k"))
        if not t or tipo not in ("lbs", "h-r", "alti", "alt", "cad", "rs"):
            continue
        if t > 1e11:
            t /= 1000                      # unas versiones van en segundos y otras en milisegundos
        if t < 1e8:
            continue
        p = por_t.setdefault(int(t), [int(t)] + [None] * 8)
        if tipo == "lbs":
            la, lo = _num(c.get("lat")), _num(c.get("lon"))
            if la is not None and lo is not None and (la, lo) not in ((90, -80), (0, 0)) and abs(la) < 90:
                p[1], p[2] = la, lo         # 90,-80 marca una pausa
            continue
        v = _num(c.get("v"))
        if v is None:
            continue
        if tipo == "h-r" and 25 < v < 250:
            p[4] = round(v)
        elif tipo in ("alti", "alt") and -500 < v < 9000:
            p[3] = v
        elif tipo == "cad" and v < 255:
            p[5] = round(v)
        elif tipo == "rs" and v >= 0:
            p[8] = v / 10
    # pulso, altura y posición llegan en segundos distintos: se arrastra el último valor
    ultimo = [None] * 9
    for t in sorted(por_t):
        p = por_t[t]
        for i in (1, 2, 3, 4, 5, 8):
            ultimo[i] = p[i] = p[i] if p[i] is not None else ultimo[i]
    return [tuple(p) for p in por_t.values()]


def _lineas(f, codigo="utf-8"):
    t = io.TextIOWrapper(f, codigo, errors="replace", newline="")
    while linea := t.readline(MAX_LINEA):
        if len(linea) >= MAX_LINEA:
            raise ValueError("línea demasiado larga")
        yield linea


# --- Strava: activities.csv ----------------------------------------------------------------------
STRAVA_DEPORTE = {k.lower(): k for k in FAMILIA} | {
    "carrera": "Run", "carreravirtual": "VirtualRun", "caminata": "Walk", "senderismo": "Hike", "bicicleta": "Ride",
    "bicicletavirtual": "VirtualRide", "entrenamientoconpesas": "WeightTraining", "natacion": "Swim", "piragua": "Canoeing",
    "remo": "Rowing", "tenis": "Tennis", "futbol": "Soccer", "footballsoccer": "Soccer", "escalada": "RockClimbing",
    "rockclimb": "RockClimbing"}
MESES = {m: i % 12 + 1 for i, m in enumerate("ene feb mar abr may jun jul ago sep oct nov dic jan _ _ apr _ _ _ aug _ _ _ dec".split())}


def _fecha_strava(t):
    """«16 dic 2026, 18:15:00» o «Dec 16, 2026, 6:15:00 PM», en UTC. None si no se entiende: mejor contarlo que inventarlo."""
    m = re.fullmatch(r"(\d+) ([a-z]+) (\d{4}), (\d+):(\d+):(\d+)", s := simple(t).replace(".", "").strip())
    if m:
        d, mes, a, h, mi, seg = m.groups()
    elif m := re.fullmatch(r"([a-z]+) (\d+), (\d{4}), (\d+):(\d+):(\d+)\s*([ap])m", s):
        mes, d, a, h, mi, seg, x = m.groups()
        h = int(h) % 12 + 12 * (x == "p")
    else:
        return None
    try:
        return datetime(int(a), MESES[mes[:3]], int(d), int(h), int(mi), int(seg), tzinfo=UTC).timestamp()
    except (KeyError, ValueError):
        return None


# --- reparto ----------------------------------------------------------------------------------------
class Importacion:
    def __init__(self, avisa=lambda r: None):
        self.r = {"leidos": 0, "actividades": 0, "nuevas": 0, "dias": 0, "ignorados": 0, "errores": 0}
        self.avisa, self.total, self.nombres, self.tanda, self.suelto = avisa, 0, {}, [], False
        self.huawei = HuaweiDias()

    # guardar
    def _acts(self, pares, titulo=None):
        pares = [(f, s) for f, s in pares if (f["seg"] or 0) >= 60]
        if titulo and len(pares) == 1:
            f, dep = pares[0][0], titulo[1]
            f["nombre"] = titulo[0]
            if dep and (f["deporte"] in GENERICO or familia(f["deporte"]) != familia(dep)):    # el reloj afina más: trail, cinta
                f["deporte"] = dep
        self.tanda += pares
        if len(self.tanda) >= 25:
            self.guarda()

    def guarda(self):
        """De 25 en 25: una escritura en disco por fichero haría eterna una exportación grande."""
        pares, self.tanda = self.tanda, []
        with bd.abrir() as c:
            nuevas = [f for f, _ in pares if not c.execute("SELECT 1 FROM origen WHERE fuente='archivo' AND id=?", (f["id"],)).fetchone()]
        bd.guardar_origen([f for f, _ in pares])
        with bd.abrir() as c:
            c.executemany("INSERT INTO detalle(fuente,id,series) VALUES('archivo',?,?) "
                          "ON CONFLICT(fuente,id) DO UPDATE SET series=excluded.series,latidos=NULL "
                          "WHERE excluded.series LIKE '%\"heartrate\"%' OR COALESCE(detalle.series,'') NOT LIKE '%\"heartrate\"%'",
                          [(f["id"], json.dumps(s)) for f, s in pares if s])
        self.r["actividades"] += len(pares)
        self.r["nuevas"] += len({f["id"] for f in nuevas})

    def _dias(self, filas):
        limpias = {}
        for f in filas:
            try:
                dia = date.fromisoformat(f.pop("dia")).isoformat()
            except (TypeError, ValueError):
                continue
            buenos = {k: n for k, v in f.items() if (n := _num(v)) and 0 < n < 1e6}
            if buenos:
                limpias.setdefault(dia, {"dia": dia}).update(buenos)
        bd.guardar_bienestar(limpias.values(), completa=True)
        self.r["dias"] += len(limpias)

    # leer
    def _una_a_una(self, lee, registros):
        """Un registro raro cuenta como error y no se lleva por delante a los demás."""
        for r in registros:
            try:
                yield from lee([r])
            except Exception:
                self.r["errores"] += 1

    def fichero(self, nombre, f, tam):
        """Un fichero suelto o una entrada de un zip."""
        n = nombre.lower().replace("\\", "/")
        base = PurePosixPath(n).name
        self.r["leidos"] += 1
        if self.r["leidos"] % 20 == 0:
            self.avisa(self.r)
        try:
            if not self._uno(n, base, f, tam, self.nombres.get(nombre)):
                self.r["ignorados"] += 1
        except Exception as e:            # un fichero roto no para los demás
            if isinstance(e, sqlite3.OperationalError) or self.suelto and isinstance(e, NoSirve):
                raise                     # sin sitio o con la base ocupada no es culpa del fichero
            self.r["errores"] += 1

    def _uno(self, n, base, f, tam, titulo):
        if n.startswith("routes/") or tam == 0:
            return False
        m = re.search(r"\.(fit|tcx|gpx)(\.gz)?$", base)
        if m:
            b = f.read(MAX_FICHERO + 1)
            if m[2]:
                b = gzip.GzipFile(fileobj=io.BytesIO(b)).read(MAX_FICHERO + 1)
            if len(b) > MAX_FICHERO:
                raise ValueError("demasiado grande")
            pares = list({"fit": de_fit, "tcx": de_tcx, "gpx": de_gpx}[m[1]](b))
            self._acts(pares, titulo)
            return bool(pares)
        if base.endswith(".csv"):
            return self._tabla(base, f)
        if base.endswith(".json"):
            if "motion path detail" in n:
                for par in self._una_a_una(huawei_entrenos, _trozos_json(f)):
                    self._acts([par])
                return True
            for donde, suma in (("health detail data", self.huawei.salud), ("sport per minute merged data", self.huawei.movimiento)):
                if donde in base:
                    self.huawei.sirve = False
                    for i, x in enumerate(_trozos_json(f)):
                        if i == 200 and donde[0] == "h" and not self.huawei.sirve:
                            return False          # cada fichero trae un solo tipo de dato: el pulso por minuto son cientos de megas que no se usan
                        try:
                            suma(x)
                        except Exception:
                            self.r["errores"] += 1
                    return True
            for clave, lee, guarda in (("summarizedactivities", garmin_entrenos, self._acts), ("sleepdata", garmin_dias, self._dias),
                                       ("udsfile", garmin_dias, self._dias)):
                if clave in base:
                    b = f.read(MAX_JSON + 1)
                    if len(b) > MAX_JSON:
                        raise ValueError("demasiado grande")
                    d = json.loads(b)
                    d = d if isinstance(d, list) else [d]
                    if lee is garmin_entrenos:
                        d = [{"summarizedActivitiesExport": [a]} for x in d for a in x.get("summarizedActivitiesExport", [])]
                    guarda(list(self._una_a_una(lee, d)))
                    return True
        return False

    def _tabla(self, base, f):
        filas = csv.DictReader(_lineas(f, "utf-8-sig"))
        cab = set(filas.fieldnames or ())
        if base.endswith("hlth_center_sport_record.csv"):
            self._acts(list(self._una_a_una(xiaomi_entrenos, filas)))
        elif base.endswith(("hlth_center_aggregated_fitness_data.csv", "hlth_center_fitness_data.csv")):
            self._dias(self._una_a_una(xiaomi_dias, filas))
        elif {"startTime", "type"} <= cab and any(c.startswith("sportTime") for c in cab):
            self._acts(list(self._una_a_una(zepp_entrenos, filas)))
        elif {"date", "deepSleepTime"} <= cab or {"date", "steps", "runDistance"} <= cab:
            self._dias(self._una_a_una(zepp_dias, filas))
        else:
            return False
        return True

    def zip(self, ruta, clave=None, dentro=0):
        try:
            fin = zipfile._EndRecData(ruta)
            if fin and fin[5] > MAX_INDICE:
                raise NoSirve("El zip trae demasiados ficheros.")
            z = pyzipper.AESZipFile(ruta)
        except (zipfile.BadZipFile, pyzipper.BadZipFile):
            if dentro:
                self.r["errores"] += 1
                return
            raise NoSirve("El zip está dañado o no se ha subido entero.") from None
        with z:
            entradas = [i for i in z.infolist() if not i.is_dir()]
            if len(entradas) > MAX_ENTRADAS:
                raise NoSirve("El zip trae demasiados ficheros.")
            if any(i.compress_type not in (0, 8) for i in entradas):      # bzip2 y LZMA se hinchan sin límite
                raise NoSirve("Ese zip usa una compresión que no admito. Vuelve a comprimirlo como zip normal.")
            if clave:
                z.setpassword(clave.encode())
            cifrada = next((i for i in entradas if i.flag_bits & 1 and i.file_size), None)
            if cifrada:
                try:
                    with z.open(cifrada) as f:
                        f.read(64)
                except Exception:
                    raise ClaveMala from None
            self._nombres_strava(z, entradas)
            for i in entradas:
                es_zip = i.filename.lower().endswith(".zip")
                if not es_zip and not re.search(r"\.(fit|tcx|gpx)(\.gz)?$|\.csv$|\.json$", i.filename.lower()):
                    self.r["ignorados"] += 1
                    continue
                self.total += i.file_size
                if self.total > MAX_TOTAL:
                    raise NoSirve("El zip ocupa demasiado al descomprimirse.")
                if i.file_size > MAX_TABLA or es_zip and dentro >= 2:
                    self.r["ignorados"] += 1
                    continue
                with z.open(i) as f:
                    if es_zip and i.compress_type == 0 and not i.flag_bits & 1:
                        self.zip(f, clave, dentro + 1)         # sin comprimir se lee donde está: en un móvil la copia no cabría
                    elif es_zip:
                        self._zip_dentro(f, clave, dentro)
                    else:
                        self.fichero(i.filename, f, i.file_size)

    def _zip_dentro(self, f, clave, dentro):
        with tempfile.TemporaryFile(dir=config.DATOS) as t:
            n = 0
            while b := f.read(2**20):
                n += len(b)
                if n > MAX_TABLA:
                    raise NoSirve("El zip ocupa demasiado al descomprimirse.")
                t.write(b)
            t.seek(0)
            self.zip(t, clave, dentro + 1)

    def _nombres_strava(self, z, entradas):
        """Los ficheros de Strava no llevan el nombre ni el deporte: están en activities.csv. Ahí salen también los entrenos sin fichero."""
        for i in entradas:
            if PurePosixPath(i.filename).name == "activities.csv" and i.file_size < MAX_FICHERO:
                with z.open(i) as f:
                    for fila in csv.reader(_lineas(f)):
                        if len(fila) < 5 or not fila[0].isdigit():
                            continue
                        dep = STRAVA_DEPORTE.get(re.sub(r"[^a-z]", "", simple(fila[3])))
                        if suyo := next((x for x in fila if x.startswith("activities/")), None):
                            self.nombres[i.filename[:-len("activities.csv")] + suyo] = (fila[2][:200], dep)
                        elif (utc := _fecha_strava(fila[1])) and len(fila) > 17 and (_num(fila[15]) or 0) >= 60:
                            self._acts([_actividad(utc, dep or "Workout", nombre=fila[2], total=_num(fila[15]),
                                                   seg=_num(fila[16]) or _num(fila[15]), km=(_num(fila[17]) or 0) / 1000 or None)])
                        else:
                            self.r["errores"] += 1


def importar(ruta, nombre, clave=None, avisa=lambda r: None):
    """Lee un fichero del disco y devuelve el recuento."""
    imp = Importacion(avisa)
    with open(ruta, "rb") as f:
        inicio = f.read(12)
        f.seek(0)
        if inicio[:2] == b"PK":
            imp.zip(f, clave)
        else:
            if inicio[8:12] == b".FIT" and not re.search(r"\.fit$", nombre.lower()):
                nombre += ".fit"
            f.seek(0, 2)
            tam = f.tell()
            f.seek(0)
            imp.suelto = True
            imp.fichero(nombre, f, tam)
    imp.guarda()
    imp._dias(imp.huawei.dias())
    r = imp.r
    if not r["actividades"] and not r["dias"]:
        raise NoSirve("No he encontrado entrenos ni días en ese fichero." if not r["errores"] else "No he podido leer ese fichero.")
    return r
