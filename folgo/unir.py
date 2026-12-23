"""Une en una sola actividad lo que varias fuentes (o dos relojes) han grabado a la vez.

Lo recibido no se toca nunca: aquí solo se decide qué registros son la misma actividad y qué dato
gana en cada campo. Las correcciones hechas a mano mandan sobre todo lo demás.
"""
import json
import threading
from datetime import datetime

from . import bd
from .deportes import CON_DISTANCIA, GENERICO, SIN_DISTANCIA, aplicar_reglas, compatibles, familia

PRIORIDAD = {"strava": 0, "intervals": 1}
CERCA = 600          # segundos entre inicios para considerar el mismo entreno en dos fuentes
SOLAPE = 0.6         # parte de la actividad corta que tiene que coincidir en el tiempo
_uno = threading.Lock()
DUDA = 0.15          # diferencia entre fuentes a partir de la cual se marca para revisar


def _t(f):
    return datetime.fromisoformat(f["inicio"]).timestamp()


def _dura(f):
    return max(f["total"] or 0, f["seg"] or 0, 60)


def _parecido(a, b, margen):
    return bool(a and b) and abs(a - b) / max(a, b) <= margen


def distancia(a, b):
    """Cuánto se alejan dos registros (menos es mejor) o None si no son la misma actividad."""
    ta, tb = _t(a), _t(b)
    da, db = _dura(a), _dura(b)
    salto = abs(ta - tb)
    comp = compatibles(a["deporte"], b["deporte"])
    solape = (min(ta + da, tb + db) - max(ta, tb)) / min(da, db)
    if a["fuente"] == b["fuente"]:
        # dos relojes subiendo a la misma cuenta: exigente, porque también hay entrenos seguidos
        return salto if comp and solape >= 0.7 and _parecido(da, db, 0.5) else None
    if salto <= CERCA and (comp or solape >= 0.8):
        return salto
    if comp and solape >= SOLAPE:
        return salto
    # misma actividad con la hora mal puesta (UTC frente a hora local)
    if comp and any(abs(salto - h * 3600) <= 90 for h in (1, 2)):
        campo, margen = ("km", 0.03) if familia(a["deporte"]) in CON_DISTANCIA else ("seg", 0.03)
        if _parecido(a[campo], b[campo], margen):
            return salto
    return None


def agrupar(filas, aparte=frozenset()):
    grupos = []
    for f in sorted(filas, key=lambda x: (PRIORIDAD.get(x["fuente"], 9), x["inicio"], x["id"])):
        mejor = None
        if (f["fuente"], f["id"]) not in aparte:
            t = _t(f)
            for g in grupos:
                if abs(g["t"] - t) > 86400 or g["aparte"]:
                    continue
                ds = [distancia(m, f) for m in g["filas"]]
                ds = [d for d in ds if d is not None]
                if ds and (mejor is None or min(ds) < mejor[0]):
                    mejor = (min(ds), g)
        if mejor:
            mejor[1]["filas"].append(f)
        else:
            grupos.append({"t": _t(f), "filas": [f], "aparte": (f["fuente"], f["id"]) in aparte})
    return [g["filas"] for g in grupos]


def _primero(filas, campo):
    return next((f[campo] for f in filas if f[campo]), None)


def fundir(filas, reglas=None, correcciones=None):
    """Un registro final por grupo. Devuelve None si está oculta."""
    filas = sorted(filas, key=lambda f: (PRIORIDAD.get(f["fuente"], 9), -(f["seg"] or 0)))
    p = filas[0]
    # un trozo suelto dentro de una salida larga se absorbe, pero sus cifras no valen para el total
    enteras = [f for f in filas if _dura(f) >= _dura(p) / 2]
    concreto = next((f for f in filas if f["deporte"] not in GENERICO), p)
    dep = aplicar_reglas(p["deporte"], p["nombre"], p["inicio"][:10], reglas)
    if dep in GENERICO:
        dep = concreto["deporte"]
    a = {"id": f"{p['fuente']}-{p['id']}", "inicio": p["inicio"], "deporte": dep, "nombre": p["nombre"]}
    for k in ("seg", "km", "desnivel", "kcal", "pulso", "pulso_max", "carga"):
        a[k] = _primero(enteras, k)
    a["traza"] = max((f["traza"] or "" for f in enteras), key=len) or None
    if familia(dep) in SIN_DISTANCIA:
        a["km"] = a["desnivel"] = None
    if a["km"] and (a["desnivel"] or 0) > 200 * a["km"]:
        a["desnivel"] = None                 # altímetro roto: una cuesta media del 20 % no existe
    dudas = []
    # un archivo solo completa: si difiere de lo que da la API (p. ej. un entreno recortado después), no hay duda
    fiables = [f for f in enteras if f["fuente"] != "archivo"] or enteras
    for k in ("seg", "km"):
        if a[k] is None:
            continue
        vs = [f[k] for f in fiables if f[k]]
        if len(vs) > 1 and (max(vs) - min(vs)) / max(vs) > DUDA:
            dudas.append(k)
    for f in filas:
        for k, v in (correcciones or {}).get((f["fuente"], f["id"]), {}).items():
            if k == "oculta" and v:
                return None
            if k in a and k != "id":
                a[k] = v
                dudas = [d for d in dudas if d != k]
            if k == "vista" and v:
                dudas = []
    a["origenes"] = [[f["fuente"], f["id"]] for f in filas]
    a["dudas"] = dudas
    return a


def _latidos():
    """Segundos en cada pulsación, una sola vez por serie: así las zonas no obligan a releer las series enteras."""
    with bd.abrir() as c:
        nuevas = []
        for r in c.execute("SELECT fuente,id,series FROM detalle WHERE series IS NOT NULL AND latidos IS NULL"):
            s, h = json.loads(r["series"]), {}
            t, p = s.get("time") or [], s.get("heartrate") or []
            for i in range(1, min(len(t), len(p))):
                dt = t[i] - t[i - 1]
                if p[i] and 0 < dt < 300:      # un corte más largo es una pausa
                    h[round(p[i])] = h.get(round(p[i]), 0) + dt
            nuevas.append((json.dumps(h), r["fuente"], r["id"]))
        c.executemany("UPDATE detalle SET latidos=? WHERE fuente=? AND id=?", nuevas)


def recalcular():
    with _uno:       # si lo piden a la vez la web y la sincronización, el segundo tiene que ver lo que cambió el primero
        return _recalcular()


def _recalcular():
    _latidos()
    reglas, manda = bd.leer("reglas", []), bd.leer("manda")
    with bd.abrir() as c:
        filas = [dict(r) for r in c.execute("SELECT * FROM origen")]
        corr = {(r["fuente"], r["id"]): json.loads(r["cambios"]) for r in c.execute("SELECT * FROM correccion")}
        aparte = {k for k, v in corr.items() if v.get("aparte")}
        grupos = agrupar([f for f in filas if not corr.get((f["fuente"], f["id"]), {}).get("descarta")], aparte)
        if manda:  # lo que no está en la fuente que manda se aparta a una lista, salvo que se haya dado por bueno
            vale = lambda g: any(f["fuente"] == manda or corr.get((f["fuente"], f["id"]), {}).get("incluida") for f in g)
            sueltas = [a for g in grupos if not vale(g) and (a := fundir(g, reglas, corr))]
            grupos = [g for g in grupos if vale(g)]
        else:
            sueltas = []
        c.execute("INSERT OR REPLACE INTO ajuste VALUES('sueltas',?)", (json.dumps(
            [{k: a[k] for k in ("inicio", "deporte", "nombre", "seg", "km", "origenes")} for a in sueltas], ensure_ascii=False),))
        unidas = [a for g in grupos if (a := fundir(g, reglas, corr))]
        c.execute("DELETE FROM actividad")
        c.executemany(
            "INSERT INTO actividad VALUES(:id,:inicio,:deporte,:nombre,:seg,:km,:desnivel,:kcal,:pulso,:pulso_max,"
            ":carga,:traza,:origenes,:dudas)",
            [{**a, "origenes": json.dumps(a["origenes"]), "dudas": json.dumps(a["dudas"])} for a in unidas])
    return len(filas), len(unidas)
