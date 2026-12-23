"""Lo que se cambia a mano desde el panel, comprobado antes de guardarlo."""
import json
import re

from . import bd, datos, unir


class Fallo(Exception):
    def __init__(self, codigo, texto):
        self.codigo, self.texto = codigo, texto


NUMEROS = {"seg": 172800, "km": 2000, "kcal": 30000}


def corregir(d):
    fuente, i, cambios = str(d.get("fuente")), str(d.get("id")), d.get("cambios")
    if not isinstance(cambios, dict):
        raise Fallo(400, "Petición no válida")
    limpio = {}
    for k, v in cambios.items():
        if v is None or (k in ("oculta", "aparte", "vista", "descarta", "incluida") and isinstance(v, bool)):
            limpio[k] = v
        elif k in NUMEROS and isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= NUMEROS[k]:
            limpio[k] = v
        elif k == "nombre" and isinstance(v, str) and 0 < len(v) <= 200:
            limpio[k] = v
        elif k == "deporte" and isinstance(v, str) and re.fullmatch(r"[A-Za-z]{2,40}", v):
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
    unir.recalcular()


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


def ajustar(d):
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
