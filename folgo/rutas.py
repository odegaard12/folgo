"""Reconoce cuándo has repetido una ruta."""
from functools import lru_cache
from math import cos, hypot, radians

from .deportes import CON_DISTANCIA, familia

MUESTRAS = 24
CERCA = 90           # metros de separación media para dar dos trazados por iguales


def decodificar(s, tope=None):
    """Polilínea de Google a [(lat, lon)]. Con `tope`, solo los primeros puntos."""
    pts, i, v = [], 0, [0, 0]
    while i < len(s) and len(pts) != tope:
        for k in (0, 1):
            r = d = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                r |= (b & 31) << d
                d += 5
                if b < 32:
                    break
            v[k] += ~(r >> 1) if r & 1 else r >> 1
        pts.append((v[0] / 1e5, v[1] / 1e5))
    return pts


def _muestra(p, lat):
    """Puntos repartidos por igual a lo largo del recorrido, en metros. Las dos rutas usan la misma `lat`."""
    if len(p) < 2:
        return None
    k = 111320 * cos(radians(lat))
    m = [(b * k, a * 111320) for a, b in p]
    ac = [0.0]
    for a, b in zip(m, m[1:]):
        ac.append(ac[-1] + hypot(b[0] - a[0], b[1] - a[1]))
    sale, j = [], 0
    for n in range(MUESTRAS):
        q = ac[-1] * n / (MUESTRAS - 1)
        while j < len(ac) - 2 and ac[j + 1] < q:
            j += 1
        f = (q - ac[j]) / (ac[j + 1] - ac[j] or 1)
        sale.append(tuple(m[j][x] + (m[j + 1][x] - m[j][x]) * f for x in (0, 1)))
    return sale


@lru_cache(2048)
def _de(traza, lat):
    return _muestra(decodificar(traza), lat)


def iguales(a, b):
    # ponytail: un bucle empezado en otro punto no se reconoce; haría falta alinear los trazados
    # si por el medio ya se separan más de lo que se admite en total, no hace falta mirar el resto
    if min(hypot(a[12][0] - q[0], a[12][1] - q[1]) for q in (b[12], b[-13])) > MUESTRAS * CERCA:
        return False
    sep = lambda q: sum(hypot(x[0] - y[0], x[1] - y[1]) for x, y in zip(a, q)) / MUESTRAS
    return sep(b) <= CERCA or sep(b[::-1]) <= CERCA


def parecidas(c, a):
    """Todas las veces que se ha hecho esta misma ruta, en orden: [id, inicio, seg, km, pulso]."""
    if not a["traza"] or not a["km"]:
        return []
    mia = decodificar(a["traza"], 1)
    if not mia:
        return []
    lat = round(mia[0][0])             # a esta escala da igual, y lo ya calculado vale para otra ficha
    if not (base := _de(a["traza"], lat)):
        return []
    filas = c.execute("SELECT id,inicio,deporte,seg,km,pulso,traza FROM actividad WHERE traza IS NOT NULL "
                      "AND km BETWEEN ? AND ? ORDER BY inicio", (a["km"] * .93, a["km"] * 1.07)).fetchall()
    veces = [[r["id"], r["inicio"][:16], r["seg"], r["km"], r["pulso"]] for r in filas
             if familia(r["deporte"]) == familia(a["deporte"]) and (m := _de(r["traza"], lat)) and iguales(base, m)]
    return veces if len(veces) > 1 else []


def habituales(c, minimo=3):
    """Las rutas que más repites: [id de la última vez, traza, [todas las veces]]. Cuentan lo mismo que la ficha de esa última vez."""
    sale, vistas = [], set()
    for a in c.execute("SELECT id,deporte,km,traza FROM actividad WHERE traza IS NOT NULL AND km>=1 ORDER BY inicio DESC").fetchall():
        if a["id"] in vistas or familia(a["deporte"]) not in CON_DISTANCIA:      # un partido con GPS no es una ruta
            continue
        ids = [v[0] for v in parecidas(c, a)]
        if len(ids) >= minimo and not vistas & set(ids):
            sale.append([a["id"], a["traza"], ids])
            vistas |= set(ids)
    return sorted(sale, key=lambda r: -len(r[2]))[:12]
