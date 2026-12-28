"""Lo que se cambia a mano desde el panel, comprobado antes de guardarlo."""
import json
import re
from datetime import date

from . import bd, datos, unir
from .deportes import FAMILIA


class Fallo(Exception):
    def __init__(self, codigo, texto):
        self.codigo, self.texto = codigo, texto


NUMEROS = {"seg": 172800, "km": 2000, "kcal": 30000}      # la distancia también puede ser 0: un GPS que se inventó kilómetros bajo techo


def corregir(d):
    fuente, i, cambios = str(d.get("fuente")), str(d.get("id")), d.get("cambios")
    if not isinstance(cambios, dict):
        raise Fallo(400, "Petición no válida")
    limpio = {}
    for k, v in cambios.items():
        if v is None or (k in ("oculta", "aparte", "vista", "descarta", "incluida", "sincoche", "dorsal") and isinstance(v, bool)):
            limpio[k] = v
        elif k in NUMEROS and isinstance(v, (int, float)) and not isinstance(v, bool) and (0 < v or k == "km" and v == 0) and v <= NUMEROS[k]:
            limpio[k] = v
        elif k == "nombre" and isinstance(v, str) and 0 < len(v) <= 200:
            limpio[k] = v
        elif k == "deporte" and isinstance(v, str) and re.fullmatch(r"[A-Za-z]{2,40}", v):
            limpio[k] = v
        elif k == "nota" and isinstance(v, str) and 0 < len(v.strip()) <= 1000:
            limpio[k] = v.strip()
        elif k == "animo" and type(v) is int and 1 <= v <= 4:
            limpio[k] = v
        else:
            raise Fallo(400, f"Valor no válido en {str(k)[:20]}")
    with bd.abrir() as c:
        if not c.execute("SELECT 1 FROM origen WHERE fuente=? AND id=?", (fuente, i)).fetchone():
            raise Fallo(404, "No existe")
        f = c.execute("SELECT cambios FROM correccion WHERE fuente=? AND id=?", (fuente, i)).fetchone()
        final = {k: v for k, v in {**(json.loads(f[0]) if f else {}), **limpio}.items() if v is not None}
        if final:
            c.execute("INSERT OR REPLACE INTO correccion VALUES(?,?,?)", (fuente, i, json.dumps(final, ensure_ascii=False)))
        else:
            c.execute("DELETE FROM correccion WHERE fuente=? AND id=?", (fuente, i))
    if limpio.keys() - {"nota", "animo", "dorsal"}:      # estas no cambian ninguna cifra ni cómo se une nada
        unir.recalcular()


def _dorsales(x):
    """Varias a la vez: [[fuente, id, sí o no], ...]"""
    if not isinstance(x, list) or not 0 < len(x) <= 1000 or not all(
            isinstance(y, list) and len(y) == 3 and isinstance(y[0], str) and isinstance(y[1], str) and isinstance(y[2], bool) for y in x):
        raise Fallo(400, "Lista no válida")
    with bd.abrir() as c:
        c.executemany("INSERT INTO correccion SELECT fuente,id,? FROM origen WHERE fuente=? AND id=? "
                      "ON CONFLICT(fuente,id) DO UPDATE SET cambios=json_patch(cambios,excluded.cambios)",
                      [(json.dumps({"dorsal": si}), f, i) for f, i, si in x])


def _reglas(rs):
    mal = Fallo(400, "Regla no válida")
    if not isinstance(rs, list) or len(rs) > 100:
        raise mal
    limpias = []
    for x in rs:
        if not isinstance(x, dict) or not all(isinstance(x.get(k), str) for k in ("si", "a")) or len(x["si"]) > 200 \
                or not re.fullmatch(r"[A-Za-z]{2,40}", x["a"]):
            raise mal
        try:
            re.compile(x["si"])
        except re.error:
            raise mal from None
        limpias.append({k: x[k] for k in ("si", "de", "a", "desde", "hasta") if x.get(k)})
    return limpias


def _cita(x):
    """La próxima carrera o partido: nombre, día, deporte y, si se sabe, los kilómetros."""
    mal = Fallo(400, "Revisa el nombre, la fecha y los kilómetros")
    if not isinstance(x, dict) or not isinstance(x.get("nombre"), str) or not 0 < len(x["nombre"].strip()) <= 80:
        raise mal
    km = x.get("km") or 0
    if isinstance(km, bool) or not isinstance(km, (int, float)) or not 0 <= km <= 2000 or x.get("f") not in [*FAMILIA.values(), "otros"]:
        raise mal
    try:
        dia = date.fromisoformat(x["fecha"])
    except (KeyError, TypeError, ValueError):
        raise mal from None
    return {"nombre": x["nombre"].strip(), "fecha": dia.isoformat(), "km": km, "f": x["f"]}


def _texto(x, tope, vacio=False):
    if not isinstance(x, str) or len(x) > tope or not (vacio or x.strip()):
        raise ValueError
    return x.strip()


def _num(x, a, b):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not a <= x <= b:
        raise ValueError
    return x


def _plan(x):
    """Un plan de entreno: nombre, bloques, sesiones con su día y reglas. Se copia campo a campo: lo que no se conoce no entra."""
    try:
        if len(x["s"]) > 500 or not x["s"] or len(x.get("b", [])) > 20 or len(x.get("r", [])) > 30:
            raise ValueError
        dia = lambda v: date.fromisoformat(v).isoformat()
        sesiones = []
        for s in x["s"]:
            if s["f"] not in [*FAMILIA.values(), "otros"] or len(s.get("p", [])) > 300:
                raise ValueError
            n = {"d": dia(s["d"]), "f": s["f"], "n": _texto(s["n"], 80), "m": _num(s["m"], 1, 1440), "x": _texto(s.get("x", ""), 1500, True)}
            if s.get("si"):
                n["si"] = _texto(s["si"], 300)
            if s.get("p"):
                n["p"] = [[_num(t[0], 1, 36000), _num(t[1], 20, 250), _num(t[2], 20, 250), _num(t[3], 0, 200), _texto(t[4], 200, True)] for t in s["p"]]
            sesiones.append(n)
        return {"n": _texto(x["n"], 80), "s": sorted(sesiones, key=lambda s: s["d"]),
                "b": sorted(({"d": dia(b["d"]), "n": _texto(b["n"], 80), "x": _texto(b.get("x", ""), 1500, True)} for b in x.get("b", [])), key=lambda b: b["d"]),
                "r": [{"t": _texto(r["t"], 80), "x": _texto(r["x"], 1500)} for r in x.get("r", [])]}
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        raise Fallo(400, "Ese archivo no es un plan de Folgo") from None


def ajustar(d):
    if "dorsales" in d:
        _dorsales(d["dorsales"])
    if "cita" in d:
        bd.guardar("cita", d["cita"] and _cita(d["cita"]))
    if "plan" in d:
        bd.guardar("plan", d["plan"] and _plan(d["plan"]))
    if "metas" in d:
        m = d["metas"]
        if not isinstance(m, dict) or not all(k in datos.METAS and isinstance(v, (int, float)) and 0 <= v <= 10000
                                              for k, v in m.items()):
            raise Fallo(400, "Objetivos no válidos")
        bd.guardar("metas", {**datos.METAS, **m})
    if "manda" in d:
        if d["manda"] not in (None, *unir.PRIORIDAD):
            raise Fallo(400, "Fuente no válida")
        bd.guardar("manda", d["manda"])
        unir.recalcular()
    if "reglas" in d:
        limpias = _reglas(d["reglas"])
        bd.guardar("reglas", limpias)
        unir.recalcular()
