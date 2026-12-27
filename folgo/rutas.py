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


@lru_cache(4096)
def largo(traza, km):
    """Lo que mide el trazado tal como se dibuja: sin los saltos en coche o sin GPS (los mismos que descarta mapa.js)."""
    p = decodificar(traza)
    k = 111.32 * cos(radians(p[0][0])) if p else 0
    tramos = [hypot((b[1] - a[1]) * k, (b[0] - a[0]) * 111.32) for a, b in zip(p, p[1:])]
    return sum(d for d in tramos if d <= 1 or d <= km / 5)


def elegir(trazas, km):
    """El trazado que mide lo que dice la actividad. Un reloj que nadie paró sigue grabando la vuelta en coche."""
    if not trazas or not km:
        return max(trazas, key=len, default=None)
    falla = {t: abs(largo(t, km) - km) for t in trazas}
    bien = [t for t in trazas if falla[t] <= .05 * km + .1]
    t = max(bien, key=len) if bien else min(trazas, key=falla.get)       # entre los buenos, el más detallado
    return t if largo(t, km) <= 1.5 * km + .5 else None


def se_paso(fin, metros, total, km):
    """¿La grabación sigue después de acabar la actividad? Pasa al recortarla en Strava: el archivo del reloj sigue entero."""
    return bool(total and fin and fin > 1.1 * total + 120 or km and metros and metros / 1000 > 1.25 * km + .3)


def en_coche(t, m):
    """Tramos demasiado rápidos para ir a pie: [segundo en que empieza, en que acaba, metros]. Sirve para andar y correr, no para la bici."""
    p = [(x, y) for x, y in zip(t, m) if x is not None and y is not None]
    tramos, i, lento = [], 0, lambda a, b: b[1] - a[1] < 6.1 * (b[0] - a[0])
    for j in range(len(p)):
        while i < j and p[j][0] - p[i + 1][0] >= 60:
            i += 1
        dt = p[j][0] - p[i][0]
        if 60 <= dt < 180 and (p[j][1] - p[i][1]) / dt > 6.1:      # 22 km/h de media durante un minuto
            if tramos and i <= tramos[-1][1]:
                tramos[-1][1] = j
            else:
                tramos.append([i, j])
    sale = []
    for i, j in tramos:
        while i < j and lento(p[i], p[i + 1]):         # la ventana coge algo de paseo por cada lado
            i += 1
        while i < j and lento(p[j - 1], p[j]):
            j -= 1
        if i == j:
            continue
        seg, metros = p[j][0] - p[i][0], p[j][1] - p[i][1]
        salto = max(b[1] - a[1] for a, b in zip(p[i:j], p[i + 1:j + 1]))
        if seg >= 120 and metros >= 800 and salto < metros / 3:    # un salto grande es el GPS, que se había perdido
            sale.append([round(p[i][0]), round(p[j][0]), round(metros)])
    return sale


def sin_coche(series, tramos):
    """La misma grabación como si el reloj se hubiera parado en esos tramos: ni puntos, ni minutos, ni metros."""
    t = series["time"]
    fuera = lambda x: x is None or any(a < x < b for a, b, _ in tramos)
    quedan = [i for i, x in enumerate(t) if not fuera(x)]
    sale = {k: [v[i] for i in quedan] for k, v in series.items() if len(v) == len(t)}
    for k, resta in (("time", lambda a, b, m: b - a), ("distance", lambda a, b, m: m)):
        if k in sale:
            sale[k] = [v if v is None else v - sum(resta(*q) for q in tramos if t[i] >= q[1]) for i, v in zip(quedan, sale[k])]
    return sale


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
