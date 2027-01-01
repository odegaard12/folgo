"""Une en una sola actividad lo que varias fuentes (o dos relojes) han grabado a la vez.

Lo recibido no se toca nunca: aquí solo se decide qué registros son la misma actividad y qué dato
gana en cada campo. Las correcciones hechas a mano mandan sobre todo lo demás.
"""
import json
import threading
from datetime import datetime

from . import bd
from .deportes import CON_DISTANCIA, GENERICO, SIN_DISTANCIA, aplicar_reglas, compatibles, familia
from .rutas import codificar, elegir, en_coche, se_paso, sin_coche

PRIORIDAD = {"strava": 0, "intervals": 1}
CERCA = 600          # segundos entre inicios para considerar el mismo entreno en dos fuentes
SOLAPE = 0.6         # parte de la actividad corta que tiene que coincidir en el tiempo
_uno = threading.Lock()
COLUMNAS = ("id", "inicio", "deporte", "nombre", "seg", "km", "desnivel", "kcal", "pulso", "pulso_max", "carga", "traza", "origenes", "dudas")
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
    if salto <= CERCA and solape > 0 and (comp or solape >= 0.8):    # seguidos no es lo mismo que a la vez
        return salto
    if comp and solape >= SOLAPE:
        return salto
    # misma actividad con la hora mal puesta (UTC frente a hora local)
    if comp and any(abs(salto - h * 3600) <= 90 for h in (1, 2)):
        campo, margen = ("km", 0.03) if familia(a["deporte"]) in CON_DISTANCIA else ("seg", 0.03)
        if _parecido(a[campo], b[campo], margen):
            return salto
    # hecha en otro huso: un GPX o un TCX solo trae la hora UTC y se ha leído como si fuera en casa
    if comp and a.get("utc") and b.get("utc") and abs(a["utc"] - b["utc"]) <= 90:
        return salto
    return None


def agrupar(filas, aparte=frozenset()):
    grupos, dias = [], {}       # por días: solo se compara con lo de la víspera, ese día y el siguiente
    for f in sorted(filas, key=lambda x: (PRIORIDAD.get(x["fuente"], 9), x["inicio"], x["id"])):
        mejor, t = None, _t(f)
        d = int(t // 86400)
        if (f["fuente"], f["id"]) not in aparte:
            for g in sorted((g for k in (d - 1, d, d + 1) for g in dias.get(k, ())), key=lambda g: g["n"]):
                if abs(g["t"] - t) > 86400 or g["aparte"]:
                    continue
                ds = [distancia(m, f) for m in g["filas"]]
                ds = [d for d in ds if d is not None]
                if ds and (mejor is None or min(ds) < mejor[0]):
                    mejor = (min(ds), g)
        if mejor:
            mejor[1]["filas"].append(f)
        else:
            grupos.append({"n": len(grupos), "t": t, "filas": [f], "aparte": (f["fuente"], f["id"]) in aparte})
            dias.setdefault(d, []).append(grupos[-1])
    return [g["filas"] for g in grupos]


def _primero(filas, campo):
    return next((f[campo] for f in filas if f[campo]), None)


def _cortada(f):
    """La ruta sin los tramos en coche. Solo se lee la serie de las que lo piden: son las menos."""
    with bd.abrir() as c:
        s = json.loads(c.execute("SELECT series FROM detalle WHERE fuente=? AND id=?", (f["fuente"], f["id"])).fetchone()[0])
    return codificar([p for p in sin_coche(s, f["coche"]).get("latlng", []) if p and None not in p])


def fundir(filas, reglas=None, correcciones=None, manda=None):
    """Un registro final por grupo. Devuelve None si está oculta."""
    filas = sorted(filas, key=lambda f: (PRIORIDAD.get(f["fuente"], 9), -(f["seg"] or 0)))
    a_mano = [(correcciones or {}).get((f["fuente"], f["id"]), {}) for f in filas]
    p = filas[0]
    # un trozo suelto dentro de una salida larga se absorbe, pero sus cifras no valen para el total
    enteras = [f for f in filas if _dura(f) >= _dura(p) / 2]
    concreto = next((f for f in filas if f["deporte"] not in GENERICO), p)
    dep = aplicar_reglas(p["deporte"], p["nombre"], p["inicio"][:10], reglas)
    if dep in GENERICO:
        dep = concreto["deporte"]
    dep = next((c["deporte"] for c in a_mano if c.get("deporte")), dep)    # antes de decidir si la distancia vale
    a = {"id": f"{p['fuente']}-{p['id']}", "inicio": p["inicio"], "deporte": dep, "nombre": p["nombre"]}
    for k in ("seg", "km", "desnivel", "kcal", "pulso", "pulso_max", "carga"):
        a[k] = _primero(enteras, k)
    for k in ("kcal", "carga"):               # de un reloj que siguió grabando, solo la parte que toca
        de = next((_dura(f) for f in enteras if f[k]), 0)
        if _dura(p) and de > 1.25 * _dura(p):
            a[k] = round(a[k] * _dura(p) / de)
    # al recortar una actividad, Strava deja las calorías de la grabación entera: se nota en que son las mismas
    larga = next((f for f in filas[1:] if p["kcal"] and f["kcal"] == p["kcal"] and _dura(f) > _dura(p)
                  and se_paso(f["total"], (f["km"] or 0) * 1000, p["total"], p["km"])), None)
    if larga:
        a["kcal"] = round(p["kcal"] * _dura(p) / _dura(larga))
    a["traza"] = elegir([f["traza"] for f in enteras if f["traza"]], a["km"])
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
        if any(f["fuente"] == manda and f[k] == a[k] for f in fiables):
            continue                         # ya se ha dicho qué fuente vale, y es la que se enseña
        # cada fuente descuenta las paradas a su manera: si de principio a fin dura lo mismo, no hay duda
        vs = [_dura(f) if k == "seg" else f[k] for f in fiables if f[k]]
        if len(vs) > 1 and (max(vs) - min(vs)) / max(vs) > DUDA:
            dudas.append(k)
    if familia(dep) in ("caminar", "correr"):       # manda la primera grabación que valga: si Strava ya está recortada, no hay nada que avisar
        g = next((f for f in filas if f.get("coche") is not None and not se_paso(f["fin"], f["metros"], p["total"], a["km"])), None)
        tramos = g["coche"] if g else []
        if tramos and any(c.get("sincoche") for c in a_mano):
            resto = max((a["seg"] or 0) - sum(q[1] - q[0] for q in tramos), 60)
            a["kcal"] = a["kcal"] and round(a["kcal"] * min(resto / (a["seg"] or resto), 1))
            a["seg"], a["km"] = resto, a["km"] and round(max(a["km"] - sum(q[2] for q in tramos) / 1000, 0), 3)
            a["traza"] = _cortada(g) or a["traza"]
        elif tramos:
            dudas.append("coche")
    for c in reversed(a_mano):               # la última es la del registro principal, que es donde escribe la ficha
        for k, v in c.items():
            if k == "oculta" and v:
                return None
            if k in a and k != "id":
                a[k] = v
                dudas = [d for d in dudas if d != k and (d, k) != ("coche", "km")]
            if k == "vista" and v:
                dudas = []
    a["origenes"] = [[f["fuente"], f["id"]] for f in filas]
    a["dudas"] = dudas
    return a


VENTANAS = (60, 300, 1200, 3600)


def mejores_vatios(t, w):
    """[media, mejor minuto, mejores 5, 20 y 60 min], en vatios. None si no hay medidor. Un corte largo cuenta como parado."""
    p = sorted({x: y or 0 for x, y in zip(t, w) if x is not None}.items())       # un aparato puede repetir un segundo
    if len(p) < 2 or not any(y for _, y in p):
        return None
    saltos = sorted(b[0] - a[0] for a, b in zip(p, p[1:]))
    corte = max(30, 3 * saltos[len(saltos) // 2])
    energia, movido = [0.0], 0
    for (a, v), (b, _) in zip(p, p[1:]):
        vale = b - a if b - a <= corte else 0
        energia.append(energia[-1] + v * vale)
        movido += vale
    sale = [round(energia[-1] / movido)] if movido else [0]
    for largo in VENTANAS:
        mejor, j = None, 0
        for i, (x, _) in enumerate(p):
            fin = x + largo
            if fin > p[-1][0]:
                break
            while p[j + 1][0] < fin:
                j += 1
            (a, _), (b, _) = p[j], p[j + 1]
            hasta = energia[j] + (energia[j + 1] - energia[j]) * (fin - a) / (b - a)
            mejor = max(mejor or 0, (hasta - energia[i]) / largo)
        sale.append(mejor and round(mejor))
    return sale


def _latidos():
    """Segundos en cada pulsación, mejores vatios y hasta dónde llega cada serie. Una sola vez: así las zonas no obligan a releerlas enteras."""
    with bd.abrir() as c:
        nuevas = []
        for r in c.execute("SELECT fuente,id,series FROM detalle WHERE series IS NOT NULL AND (latidos IS NULL OR coche IS NULL OR potencia IS NULL)"):
            s, h = json.loads(r["series"]), {}
            t, p = s.get("time") or [], s.get("heartrate") or []
            for i in range(1, min(len(t), len(p))):
                dt = t[i] - t[i - 1]
                if p[i] and 0 < dt < 300:      # un corte más largo es una pausa
                    h[round(p[i])] = h.get(round(p[i]), 0) + dt
            m = [x for x in s.get("distance") or [] if x is not None]
            nuevas.append((json.dumps(h), t[-1] if t else 0, m[-1] - m[0] if m else None,
                           json.dumps(en_coche(t, s.get("distance") or [])), json.dumps(mejores_vatios(t, s.get("watts") or [])), r["fuente"], r["id"]))
        c.executemany("UPDATE detalle SET latidos=?,fin=?,metros=?,coche=?,potencia=? WHERE fuente=? AND id=?", nuevas)


def recalcular():
    with _uno:       # si lo piden a la vez la web y la sincronización, el segundo tiene que ver lo que cambió el primero
        return _recalcular()


def _recalcular():
    _latidos()
    reglas, manda = bd.leer("reglas", []), bd.leer("manda")
    with bd.abrir() as c:
        filas = [dict(r) for r in c.execute("SELECT * FROM origen")]
        tras = {(r[0], r[1]): {"fin": r[2], "metros": r[3], "coche": json.loads(r[4])} for r in c.execute(
            "SELECT fuente,id,fin,metros,coche FROM detalle WHERE latidos IS NOT NULL")}
        for f in filas:
            f.update(tras.get((f["fuente"], f["id"]), {}))
        corr = {(r["fuente"], r["id"]): json.loads(r["cambios"]) for r in c.execute("SELECT * FROM correccion")}
        aparte = {k for k, v in corr.items() if v.get("aparte")}
        grupos = agrupar([f for f in filas if not corr.get((f["fuente"], f["id"]), {}).get("descarta")], aparte)
        if manda:  # lo que no está en la fuente que manda se aparta a una lista, salvo que se haya dado por bueno
            vale = lambda g: any(f["fuente"] == manda or corr.get((f["fuente"], f["id"]), {}).get("incluida") for f in g)
            sueltas = [a for g in grupos if not vale(g) and (a := fundir(g, reglas, corr, manda))]
            grupos = [g for g in grupos if vale(g)]
        else:
            sueltas = []
        texto = json.dumps([{k: a[k] for k in ("inicio", "deporte", "nombre", "seg", "km", "origenes")} for a in sueltas], ensure_ascii=False)
        c.execute("INSERT INTO ajuste VALUES('sueltas',?) ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor "
                  "WHERE valor<>excluded.valor", (texto,))
        unidas = [a for g in grupos if (a := fundir(g, reglas, corr, manda))]
        nuevas = [tuple(json.dumps(a[k]) if k in ("origenes", "dudas") else a[k] for k in COLUMNAS) for a in unidas]
        if [tuple(r) for r in c.execute("SELECT * FROM actividad ORDER BY rowid")] != nuevas:      # si no, se gastaría la tarjeta SD en balde
            c.execute("DELETE FROM actividad")
            c.executemany(f"INSERT INTO actividad VALUES({','.join('?' * len(COLUMNAS))})", nuevas)
    return len(filas), len(unidas)
