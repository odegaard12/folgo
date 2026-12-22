"""Lo que el panel necesita, ya calculado."""
import json

from . import bd, config
from .deportes import CON_DISTANCIA, FAMILIA, familia
from .fuentes import Limite, SinPermiso, intervals, strava

METAS = {"horas": 6, "dias": 4, "fuerza": 2, "correr": 60, "sueno": 7.5}
MEDIDAS = ["400m", "1K", "1 mile", "5K", "10K", "15K", "Half-Marathon", "Marathon"]
MAX_PUNTOS = 1200


def _carga(a, reposo, maximo):
    """Carga de la fuente; si no hay, se estima con el pulso y, sin pulso, con la duración."""
    if a["carga"]:
        return round(a["carga"])
    h = (a["seg"] or 0) / 3600
    if a["pulso"] and maximo > reposo:
        umbral = reposo + 0.85 * (maximo - reposo)
        intensidad = min(1.3, max(0.2, (a["pulso"] - reposo) / (umbral - reposo)))
        return round(h * 100 * intensidad**2)
    return round(h * (25 if familia(a["deporte"]) in ("suave", "caminar") else 45))


def todo():
    with bd.abrir() as c:
        filas = [dict(r) for r in c.execute("SELECT * FROM actividad ORDER BY inicio")]
        bien = [dict(r) for r in c.execute("SELECT * FROM bienestar ORDER BY dia")]
        fuerza = [list(r) for r in c.execute("SELECT dia,ejercicio,peso,reps,volumen FROM fuerza ORDER BY dia")]
        resumenes = {r[0]: json.loads(r[1]) for r in c.execute(
            "SELECT id,resumen FROM detalle WHERE fuente='strava' AND resumen IS NOT NULL")}
        registros = dict(c.execute("SELECT fuente,COUNT(*) FROM origen GROUP BY fuente").fetchall())
    rep = sorted(b["reposo"] for b in bien if b["reposo"])
    maxs = sorted(a["pulso_max"] for a in filas if a["pulso_max"] and a["pulso_max"] < 215)
    reposo = rep[len(rep) // 2] if rep else 60
    maximo = maxs[int(len(maxs) * 0.99)] if maxs else 185     # el 1 % más alto suele ser un fallo del sensor
    acts, esfuerzos = [], {}
    for a in filas:
        o = json.loads(a["origenes"])
        acts.append({"id": a["id"], "t": a["inicio"][:16], "s": a["deporte"], "f": familia(a["deporte"]),
                     "n": a["nombre"] or "", "m": a["seg"] or 0, "km": a["km"] or 0, "d": round(a["desnivel"] or 0),
                     "c": a["kcal"] or 0, "p": a["pulso"] or 0, "x": a["pulso_max"] or 0,
                     "l": _carga(a, reposo, maximo), "o": o, "q": json.loads(a["dudas"]), "r": bool(a["traza"])})
        if familia(a["deporte"]) == "correr":
            for f, i in o:
                for nombre, _, seg in resumenes.get(i, {}).get("esfuerzos", []) if f == "strava" else []:
                    if nombre in MEDIDAS:
                        esfuerzos.setdefault(nombre, []).append([seg, a["id"]])
    return {"acts": acts, "bienestar": bien, "fuerza": fuerza, "metas": bd.leer("metas", METAS),
            "esfuerzos": {k: sorted(esfuerzos[k])[:3] for k in MEDIDAS if k in esfuerzos},
            "pulso": {"reposo": reposo, "max": maximo}, "familias": FAMILIA, "distancia": sorted(CON_DISTANCIA),
            "estado": bd.leer("estado", {}), "registros": registros, "reglas": bd.leer("reglas", []),
            "manda": bd.leer("manda"), "sueltas": bd.leer("sueltas", []),
            "detalles": [len(resumenes), registros.get("strava", 0)],
            "strava": bool(config.STRAVA_ID and config.STRAVA_SECRETO), "demo": bd.leer("demo", False)}


def rutas():
    with bd.abrir() as c:
        return [list(r) for r in c.execute("SELECT id,traza FROM actividad WHERE traza IS NOT NULL ORDER BY inicio")]


def ocultas():
    with bd.abrir() as c:
        return [{**dict(r), "cambios": json.loads(r["cambios"])} for r in c.execute(
            "SELECT o.fuente,o.id,o.inicio,o.nombre,o.deporte,k.cambios FROM correccion k JOIN origen o USING(fuente,id) "
            "ORDER BY o.inicio DESC") if json.loads(r["cambios"]).keys() & {"oculta", "aparte", "descarta", "incluida"}]


def _reducir(s):
    n = max((len(v) for v in s.values()), default=0)
    paso = max(1, -(-n // MAX_PUNTOS))
    return {k: v[::paso] for k, v in s.items() if len(v) == n}


def detalle(i):
    with bd.abrir() as c:
        a = c.execute("SELECT * FROM actividad WHERE id=?", (i,)).fetchone()
        if not a:
            return None
        origenes = json.loads(a["origenes"])
        filas = [dict(c.execute("SELECT * FROM origen WHERE fuente=? AND id=?", (f, x)).fetchone()) for f, x in origenes]
        guardado = {(f, x): c.execute("SELECT resumen,series FROM detalle WHERE fuente=? AND id=?", (f, x)).fetchone()
                    for f, x in origenes}
    series, parciales, aviso = None, [], None
    for g in guardado.values():          # lo guardado va antes que gastar consultas
        if g and g["resumen"]:
            parciales = parciales or json.loads(g["resumen"])["parciales"]
        if g and g["series"]:
            series = series or json.loads(g["series"])
    for f, x in guardado:
        if series:
            break
        fuente = {"strava": strava, "intervals": intervals}.get(f)
        if not fuente or not fuente.activa():
            continue
        try:
            series = _reducir(fuente.series(x))
        except Limite:
            aviso = "Strava pide esperar unos minutos para dar el detalle."
        except (SinPermiso, RuntimeError, OSError, ValueError):
            aviso = "La fuente no ha dado el detalle de esta actividad."
        if series:
            with bd.abrir() as c:
                c.execute("INSERT INTO detalle(fuente,id,series) VALUES(?,?,?) "
                          "ON CONFLICT(fuente,id) DO UPDATE SET series=excluded.series", (f, x, json.dumps(series)))
    for o in filas:
        o["traza"] = bool(o["traza"])
    return {"id": i, "traza": a["traza"], "series": series, "parciales": parciales, "origenes": filas,
            "aviso": None if series else aviso}
