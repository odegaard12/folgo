"""Lo que se cambia a mano desde el panel, comprobado antes de guardarlo."""
import json
import re
from datetime import date, timedelta

from . import bd, datos, unir
from . import rodillo as envio
from .deportes import FAMILIA
from .fuentes import Limite, SinPermiso, intervals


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
            if s.get("e") in ("si", "no"):
                n["e"] = s["e"]
            if s.get("p"):
                n["p"] = [[_num(t[0], 1, 36000), _num(t[1], 20, 250), _num(t[2], 20, 250), _num(t[3], 0, 200), _texto(t[4], 200, True)] for t in s["p"]]
            sesiones.append(n)
        return {"n": _texto(x["n"], 80), "s": sorted(sesiones, key=lambda s: s["d"]),
                "b": sorted(({"d": dia(b["d"]), "n": _texto(b["n"], 80), "x": _texto(b.get("x", ""), 1500, True)} for b in x.get("b", [])), key=lambda b: b["d"]),
                "r": [{"t": _texto(r["t"], 80), "x": _texto(r["x"], 1500)} for r in x.get("r", [])]}
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        raise Fallo(400, "Ese archivo no es un plan de Folgo") from None


def _semanas(x):
    """Semanas guardadas para repetir: un nombre y sus sesiones. De la fecha solo cuenta el día de la semana."""
    if not isinstance(x, list) or len(x) > 40:
        raise Fallo(400, "Puedes guardar hasta 40 semanas")
    limpias = [_plan(s) for s in x]
    if any(len(s["s"]) > 60 for s in limpias):
        raise Fallo(400, "Esa semana tiene demasiadas sesiones")
    return [{"n": s["n"], "s": [{k: v for k, v in q.items() if k != "e"} for q in s["s"]]} for s in limpias]


def _sesion(x):
    """Añade una sesión al plan, o cambia, quita, mueve o da por hecha una que ya está. Va con su día y su nombre: si el plan ya es otro, no se toca."""
    p = bd.leer("plan")
    if isinstance(x, dict) and "nueva" in x:
        p = p or {"n": "Mi plan", "s": []}
        return bd.guardar("plan", _plan({**p, "s": [*p["s"], x["nueva"]]}))
    try:
        s = p["s"][x["i"]] if type(x["i"]) is int and x["i"] >= 0 else None
        if (s["d"], s["n"]) != (x["d"], x["n"]) or x.get("e") not in ("si", "no", None):
            raise ValueError
    except (KeyError, TypeError, ValueError, IndexError):
        raise Fallo(409, "El plan ha cambiado. Vuelve a abrir la página.") from None
    if "a" in x:
        s["d"] = x["a"]
    if "e" in x:
        s["e"] = x["e"]
    if "pon" in x:
        n = x["pon"] if isinstance(x["pon"], dict) else {}
        n = {k: n.get(k) for k in ("f", "n", "m", "x")}
        if (n["f"], n["m"]) != (s["f"], s["m"]):
            s.pop("p", None)    # los tramos eran de la sesión de antes
        s.update(n)
    if x.get("quita") is True:
        p["s"].remove(s)
    bd.guardar("plan", _plan(p) if p["s"] else None)


def _molestia(x):
    """Lo que te duele y cuánto, de 0 a 10, un número por día."""
    if x is None:
        return bd.guardar("molestia", None)
    m = bd.leer("molestia") or {"n": "", "d": {}}
    try:
        if "n" in x:
            m["n"] = _texto(x["n"], 40)
        if "dia" in x:
            dia = date.fromisoformat(x["dia"])
            if not date(2000, 1, 1) <= dia <= date.today() + timedelta(days=1) or x["v"] is not None and (type(x["v"]) is not int or not 0 <= x["v"] <= 10):
                raise ValueError
            m["d"] = {k: v for k, v in {**m["d"], dia.isoformat(): x["v"]}.items() if v is not None}
        if not m["n"]:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise Fallo(400, "Revisa el nombre, el día y el número") from None
    bd.guardar("molestia", m)


def _habito(x):
    """Algo que quieres hacer todos los días, como unos ejercicios. El nombre lo distingue: se apunta, se tacha un día o se quita."""
    hs = bd.leer("habitos") or []
    try:
        n = _texto(x["n"], 60)
        h = next((q for q in hs if q["n"] == n), None)
        if x.get("quita") is True:
            hs = [q for q in hs if q["n"] != n]
        elif "dia" in x:
            dia = date.fromisoformat(x["dia"])
            if type(x["v"]) is not bool or not date(2000, 1, 1) <= dia <= date.today() + timedelta(days=1):
                raise ValueError
            h["d"] = sorted({*h["d"], dia.isoformat()} if x["v"] else {*h["d"]} - {dia.isoformat()})
        else:
            t = _texto(x.get("x", ""), 500, True)
            if h:
                h["x"] = t
            elif len(hs) < 10:
                hs.append({"n": n, "x": t, "d": []})
            else:
                raise Fallo(400, "Puedes tener hasta 10")
    except (KeyError, TypeError, ValueError, AttributeError):
        raise Fallo(400, "Revisa el nombre y el día") from None
    bd.guardar("habitos", hs or None)


def _peso(x):
    """Los kilos de un día. Sin número, se quita el de ese día."""
    try:
        dia, v = date.fromisoformat(x["dia"]), x["v"]
        if not date(2000, 1, 1) <= dia <= date.today() + timedelta(days=1) or v is not None and (type(v) not in (int, float) or not 20 <= v <= 400):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise Fallo(400, "El peso va en kilos, de 20 a 400") from None
    if v is not None:
        return bd.guardar_bienestar([{"dia": dia.isoformat(), "peso": round(v, 1)}])
    with bd.abrir() as c:
        c.execute("UPDATE bienestar SET peso=NULL WHERE dia=?", (dia.isoformat(),))
        c.execute(f"DELETE FROM bienestar WHERE dia=? AND COALESCE({','.join(bd.DIA[1:])}) IS NULL", (dia.isoformat(),))


def _ftp(w):
    if w is not None and (type(w) is not int or not 50 <= w <= 600):
        raise Fallo(400, "El FTP va en vatios, de 50 a 600")
    return w


def _ftp_en_los_dos(w):
    intervals.poner_ftp(w)
    bd.guardar("ftp", w)
    if g := bd.leer("rodillo"):
        bd.guardar("rodillo", {**g, "ftp": w})
    return {"ftp": w}


def rodillo(d):
    """Pone los entrenos de bici del plan en el calendario de intervals.icu, o los quita. Con «ftp», cambia el de allí."""
    if "ftp" in d and _ftp(d["ftp"]) is None:
        raise Fallo(400, "Falta el FTP")
    if not intervals.activa():
        raise Fallo(400, "Conecta antes intervals.icu, en Datos.")
    try:
        return _ftp_en_los_dos(d["ftp"]) if "ftp" in d else envio.enviar(d.get("quitar") is True)
    except SinPermiso:
        raise Fallo(400, "intervals.icu no acepta la clave. Vuelve a ponerla en Datos.") from None
    except Limite:
        raise Fallo(400, "intervals.icu pide esperar un poco. Prueba en unos minutos.") from None
    except (RuntimeError, OSError, ValueError, KeyError, TypeError):
        raise Fallo(502, "intervals.icu no ha contestado bien. Prueba en un rato.") from None


def ajustar(d):
    if "dorsales" in d:
        _dorsales(d["dorsales"])
    if "cita" in d:
        bd.guardar("cita", d["cita"] and _cita(d["cita"]))
    if "plan" in d:
        bd.guardar("plan", d["plan"] and _plan(d["plan"]))
    if "semanas" in d:
        bd.guardar("semanas", _semanas(d["semanas"]))
    if "sesion" in d:
        _sesion(d["sesion"])
    if "molestia" in d:
        _molestia(d["molestia"])
    if "habito" in d:
        _habito(d["habito"])
    if "peso" in d:
        _peso(d["peso"])
    if "ftp" in d:
        bd.guardar("ftp", _ftp(d["ftp"]))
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
