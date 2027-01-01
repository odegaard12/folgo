"""Lo que el panel necesita, ya calculado."""
import json
from bisect import bisect_right
from datetime import date, datetime, timedelta

from . import bd, config, rodillo
from .deportes import CON_DISTANCIA, FAMILIA, familia
from .fuentes import Limite, SinPermiso, intervals, reducir, strava
from .rutas import habituales, parecidas, se_paso, sin_coche

METAS = {"horas": 6, "dias": 4, "fuerza": 2, "correr": 60, "ano": 0, "sueno": 7.5}
MEDIDAS = ["400m", "1K", "1 mile", "5K", "10K", "15K", "Half-Marathon", "Marathon"]
ZONAS = (.6, .7, .8, .9)      # partes del pulso máximo que separan las cinco zonas


def _carga(a, reposo, maximo, vatios=None, ftp=None):
    """Carga de la fuente; si no hay, se estima con el pulso; sin pulso, con los vatios, y si no, con la duración."""
    if a["carga"]:
        return round(a["carga"])
    h = (a["seg"] or 0) / 3600
    if a["pulso"] and maximo > reposo:
        umbral = reposo + 0.85 * (maximo - reposo)
        intensidad = min(1.3, max(0.2, (a["pulso"] - reposo) / (umbral - reposo)))
        return round(h * 100 * intensidad**2)
    if vatios and ftp:
        return round(h * 100 * min(1.3, vatios[0] / ftp)**2)
    return round(h * (25 if familia(a["deporte"]) in ("suave", "caminar") else 45))


def _ftp_de(aj, dia):
    """El FTP con el que se salió ese día. El que se pone hoy, tras una prueba, vale desde mañana."""
    h = aj.get("ftps") or [["", aj.get("ftp")]]
    return next((w for d, w in reversed(h) if d < dia), h[0][1])


def _suyo(de, origenes, dura, km):
    """Lo medido en la primera grabación que no siga después de acabar."""
    return next((q[0] for k in map(tuple, origenes) if (q := de.get(k)) and not se_paso(q[1], q[2], dura, km)), None)


def todo():
    with bd.abrir() as c:
        filas = [dict(r) for r in c.execute("SELECT * FROM actividad ORDER BY inicio")]
        bien = [dict(r) for r in c.execute("SELECT * FROM bienestar ORDER BY dia")]
        fuerza = [list(r) for r in c.execute("SELECT dia,ejercicio,peso,reps,volumen,seg FROM fuerza ORDER BY dia")]
        revisadas = c.execute("SELECT COUNT(*) FROM detalle WHERE fuente='strava' AND resumen IS NOT NULL").fetchone()[0]
        mejores = {r[0]: json.loads(r[1]) for r in c.execute(
            "SELECT id,json_extract(resumen,'$.esfuerzos') e FROM detalle WHERE fuente='strava' AND e<>'[]'")}
        principal = {(r[0], r[1]): (r[2], r[3]) for r in c.execute("SELECT fuente,id,total,km FROM origen")}
        latidos = {(r[0], r[1]): (json.loads(r[2]), r[3], r[4]) for r in c.execute(
            "SELECT fuente,id,latidos,fin,metros FROM detalle WHERE latidos IS NOT NULL AND latidos<>'{}'")}
        vatios = {(r[0], r[1]): (json.loads(r[2]), r[3], r[4]) for r in c.execute(
            "SELECT fuente,id,potencia,fin,metros FROM detalle WHERE latidos IS NOT NULL AND potencia<>'null'")}
        aj = {r[0]: json.loads(r[1]) for r in c.execute("SELECT clave,valor FROM ajuste WHERE clave IN ('metas','estado','reglas','manda','sueltas','demo','cita','plan','semanas','molestia','habitos','rodillo','ftp','ftps','equipo')")}
        equipo = {r[0]: r[1] for r in c.execute("SELECT id,equipo FROM origen WHERE fuente='strava' AND equipo IS NOT NULL")}
        cambiado = {(r[0], r[1]): json.loads(r[2]) for r in c.execute("SELECT fuente,id,cambios FROM correccion")}
        pruebas = {tuple(r) for r in c.execute("SELECT fuente,id FROM origen WHERE prueba=1")}
        registros = dict(c.execute("SELECT fuente,COUNT(*) FROM origen GROUP BY fuente").fetchall())
    rep = sorted(b["reposo"] for b in bien if b["reposo"])
    maxs = sorted(a["pulso_max"] for a in filas if a["pulso_max"] and a["pulso_max"] < 215)
    reposo = rep[len(rep) // 2] if rep else 60
    maximo = maxs[int(len(maxs) * 0.99)] if maxs else 185     # el 1 % más alto suele ser un fallo del sensor
    acts, esfuerzos, recientes = [], {}, {}
    hace90 = (date.today() - timedelta(days=90)).isoformat()
    for a in filas:
        o = json.loads(a["origenes"])
        dura, km = principal.get(tuple(o[0]), (None, None))      # los kilómetros que llegaron, no los corregidos a mano
        w = _suyo(vatios, o, dura, km or a["km"]) if familia(a["deporte"]) == "bici" else None
        acts.append({"id": a["id"], "t": a["inicio"][:16], "s": a["deporte"], "f": familia(a["deporte"]),
                     "n": a["nombre"] or "", "m": a["seg"] or 0, "km": a["km"] or 0, "d": round(a["desnivel"] or 0),
                     "c": a["kcal"] or 0, "p": a["pulso"] or 0, "x": a["pulso_max"] or 0,
                     "l": _carga(a, reposo, maximo, w, _ftp_de(aj, a["inicio"][:10])), "o": o, "q": json.loads(a["dudas"]), "r": bool(a["traza"])})
        if lat := _suyo(latidos, o, dura, km or a["km"]):
            acts[-1]["z"] = _zonas(lat, maximo)
        if w:
            acts[-1]["v"] = w
        if g := next((equipo[i] for f, i in o if f == "strava" and i in equipo), None):
            acts[-1]["g"] = g
        suyos = [cambiado.get(tuple(y), {}) for y in o]
        if next((x["dorsal"] for x in suyos if "dorsal" in x), any(tuple(y) in pruebas for y in o)):    # en una prueba cuenta el reloj de meta, con las paradas
            acts[-1]["b"] = max(a["seg"] or 0, 0 if any(x.keys() & {"seg", "sincoche"} for x in suyos) else dura or 0)
        elif any("dorsal" in x for x in suyos):
            acts[-1]["nd"] = True                        # ya ha dicho que no: no se le vuelve a proponer
        if w := next(((x, k) for k, x in enumerate(suyos) if x.keys() & {"nota", "animo"}), None):    # y en qué registro está, para cambiarla ahí
            acts[-1]["w"] = [w[0].get("animo", 0), w[0].get("nota", ""), w[1]]
        if familia(a["deporte"]) == "correr":
            for f, i in o:
                for nombre, _, seg in mejores.get(i, []) if f == "strava" else []:
                    if nombre in MEDIDAS:
                        esfuerzos.setdefault(nombre, []).append([seg, a["id"]])
                        if a["inicio"] >= hace90:
                            recientes[nombre] = min(recientes.get(nombre, [seg, a["id"]]), [seg, a["id"]])
    return {"acts": acts, "bienestar": bien, "fuerza": fuerza, "metas": {**METAS, **aj.get("metas", {})},
            "esfuerzos": {k: sorted(esfuerzos[k])[:3] for k in MEDIDAS if k in esfuerzos},
            "recientes": recientes, "pulso": {"reposo": reposo, "max": maximo}, "familias": FAMILIA, "distancia": sorted(CON_DISTANCIA),
            "estado": aj.get("estado", {}), "registros": registros, "reglas": aj.get("reglas", []),
            "manda": aj.get("manda"), "cita": aj.get("cita"), "plan": aj.get("plan"), "semanas": aj.get("semanas") or [], "molestia": aj.get("molestia"), "habitos": aj.get("habitos") or [], "ftp": aj.get("ftp"), "ftps": aj.get("ftps") or [], "rodillo": rodillo.estado(aj.get("plan"), aj.get("rodillo")), "equipo": aj.get("equipo", {}), "sueltas": aj.get("sueltas", []),
            "detalles": [revisadas, registros.get("strava", 0)],
            "strava": bool(config.STRAVA_ID and config.STRAVA_SECRETO), "demo": aj.get("demo", False)}


def rutas():
    """Las del rodillo no: llevan el GPS de un mundo virtual, y pintarían en el mapa un sitio donde no has estado."""
    with bd.abrir() as c:
        return [list(r) for r in c.execute("SELECT id,traza FROM actividad WHERE traza IS NOT NULL AND deporte NOT LIKE 'Virtual%' ORDER BY inicio")]


_ultimas = (None, None)


def repetidas():
    """Compararlas todas lleva un par de segundos en una Raspberry: mientras no cambie ninguna ruta, vale lo ya calculado."""
    global _ultimas
    with bd.abrir() as c:
        c.execute("BEGIN")          # la huella y el cálculo, sobre los mismos datos
        rs = [tuple(r) for r in c.execute("SELECT id,inicio,deporte,km,traza FROM actividad WHERE traza IS NOT NULL ORDER BY inicio,id")]
        if _ultimas[0] != rs:
            _ultimas = (rs, habituales(c))
        return _ultimas[1]


def ocultas():
    with bd.abrir() as c:
        return [{**dict(r), "cambios": json.loads(r["cambios"])} for r in c.execute(
            "SELECT o.fuente,o.id,o.inicio,o.nombre,o.deporte,k.cambios FROM correccion k JOIN origen o USING(fuente,id) "
            "ORDER BY o.inicio DESC") if json.loads(r["cambios"]).keys() & {"oculta", "aparte", "descarta", "incluida"}]


def _zonas(latidos, maximo):
    """Segundos en cada zona, a partir de los segundos que se pasó en cada pulsación."""
    z, limites = [0] * 5, [q * maximo for q in ZONAS]
    for ppm, seg in latidos.items():
        z[bisect_right(limites, int(ppm))] += seg
    return z


def _con_vatios(g):
    return bool(g and (g["potencia"] or "null") != "null")


def _pulso_de_otro(s, suyo, inicios, guardado):
    """El rodillo manda los vatios y el reloj el pulso, cada uno en su grabación: se juntan por la hora."""
    for k, g in guardado.items():
        otra = json.loads(g["series"]) if k != suyo and g and g["series"] and k in inicios and suyo in inicios else {}
        p = [(t, h) for t, h in zip(otra.get("time") or [], otra.get("heartrate") or []) if h]
        if not p:
            continue
        antes = (datetime.fromisoformat(inicios[suyo]) - datetime.fromisoformat(inicios[k])).total_seconds()
        t, sale = [q[0] for q in p], []
        for x in s["time"]:
            j = bisect_right(t, x + antes)
            q = min(p[max(0, j - 1):j + 1], key=lambda q: abs(q[0] - x - antes))
            sale.append(q[1] if abs(q[0] - x - antes) <= 30 else None)
        if any(sale):
            s["heartrate"] = sale
            return


def detalle(i):
    with bd.abrir() as c:
        a = c.execute("SELECT * FROM actividad WHERE id=?", (i,)).fetchone()
        if not a:
            return None
        origenes = json.loads(a["origenes"])
        # la fuente puede haberla borrado hace un momento y estar aún sin recalcular
        filas = [dict(r) for f, x in origenes if (r := c.execute("SELECT * FROM origen WHERE fuente=? AND id=?", (f, x)).fetchone())]
        guardado = {(f, x): c.execute("SELECT resumen,series,fin,metros,coche,potencia FROM detalle WHERE fuente=? AND id=?", (f, x)).fetchone()
                    for f, x in origenes}
        veces = parecidas(c, a)
        corregido = [[f, x, ks] for f, x in origenes if (r := c.execute("SELECT cambios FROM correccion WHERE fuente=? AND id=?", (f, x)).fetchone())
                     and (ks := [k for k in ("nombre", "deporte", "seg", "km", "kcal", "sincoche") if k in json.loads(r[0])])]
        ejercicios = []
        if familia(a["deporte"]) == "fuerza":  # Hevy no dice a qué actividad pertenece: va con la más larga de ese día
            del_dia = [r for r in c.execute("SELECT id,deporte,seg FROM actividad WHERE substr(inicio,1,10)=?", (a["inicio"][:10],))
                       if familia(r["deporte"]) == "fuerza"]
            if max(del_dia, key=lambda r: r["seg"] or 0)["id"] == i:
                ejercicios = [[r[0], json.loads(r[1])] for r in c.execute(
                    "SELECT ejercicio,series FROM fuerza WHERE dia=? AND series IS NOT NULL ORDER BY rowid", (a["inicio"][:10],))]
    series, parciales, aviso, coche, suya = None, [], None, [], None
    orden = sorted(guardado, key=lambda k: not _con_vatios(guardado[k])) if familia(a["deporte"]) == "bici" else list(guardado)
    for k in orden:          # lo guardado va antes que gastar consultas
        g = guardado[k]
        if g and g["resumen"]:
            parciales = parciales or json.loads(g["resumen"])["parciales"]
        if g and g["series"] and not se_paso(g["fin"], g["metros"], filas and filas[0]["total"], filas and filas[0]["km"] or a["km"]):
            if not series:
                series, tramos, suya = json.loads(g["series"]), json.loads(g["coche"] or "[]"), k
                if "coche" in json.loads(a["dudas"]):
                    coche = tramos
                elif tramos and any("sincoche" in q[2] for q in corregido):
                    series, parciales = sin_coche(series, tramos), None       # los parciales de Strava llevan el coche dentro
    for f, x in guardado:
        if series:
            break
        fuente = {"strava": strava, "intervals": intervals}.get(f)
        if not fuente or not fuente.activa():
            continue
        try:
            series = reducir(fuente.series(x))
        except Limite:
            aviso = "Strava pide esperar unos minutos para dar el detalle."
        except (SinPermiso, RuntimeError, OSError, ValueError):
            aviso = "La fuente no ha dado el detalle de esta actividad."
        if series:
            with bd.abrir() as c:                  # si se ha borrado mientras contestaba, no vuelve a entrar
                c.execute("INSERT INTO detalle(fuente,id,series) SELECT ?,?,? WHERE EXISTS(SELECT 1 FROM origen WHERE fuente=? AND id=?) "
                          "ON CONFLICT(fuente,id) DO UPDATE SET series=excluded.series,latidos=NULL", (f, x, json.dumps(series), f, x))
    if suya and _con_vatios(guardado[suya]) and not any(series.get("heartrate") or []):
        _pulso_de_otro(series, suya, {(f["fuente"], f["id"]): f["inicio"] for f in filas}, guardado)
    for o in filas:
        o["traza"] = bool(o["traza"])
        o["sigue"] = se_paso(o["total"], (o["km"] or 0) * 1000, filas[0]["total"], filas[0]["km"])
    return {"id": i, "traza": a["traza"], "series": series, "parciales": parciales or [], "origenes": filas, "veces": veces, "ejercicios": ejercicios, "corregido": corregido, "coche": coche,
            "aviso": None if series else aviso}
