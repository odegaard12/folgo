"""Lleva los entrenos de bici del plan al calendario de intervals.icu, de donde los leen MyWhoosh y otras aplicaciones de rodillo.

Solo toca lo que ha creado Folgo: guarda el número de cada entreno enviado y nunca borra por fechas ni por nombre."""
from datetime import datetime
from zoneinfo import ZoneInfo

from . import bd, config
from .fuentes import intervals


def _tiempo(s):
    return (f"{s // 60}m" if s >= 60 else "") + (f"{s % 60}s" if s % 60 else "")


def pasos(p):
    """Los tramos en el formato de intervals.icu. Sin textos y con las rampas en escalones: MyWhoosh lee cualquier número
    de un texto como repeticiones, y una rampa la deja en su media."""
    filas = []
    for seg, a, b, cad, _ in p:
        n = 1 if a == b else max(1, min(6, seg // 60))
        for i in range(n):
            dura = seg * (i + 1) // n - seg * i // n
            filas.append(f"- {_tiempo(dura)} {round(a + (b - a) * (i + .5) / n)}%" + (f" {round(cad)}rpm" if cad else ""))
    return "\n".join(filas)


def _hoy():
    return datetime.now(ZoneInfo(config.ZONA)).date().isoformat()       # el contenedor va en UTC


def _falta(plan, puestos):
    """Qué hay que crear y qué hay que quitar para que allí esté lo mismo que en el plan, de hoy en adelante."""
    hoy = _hoy()
    nuevas, libres = [], [e for e in puestos if e["d"] >= hoy]
    for s in (plan or {}).get("s", ()):
        if s["d"] < hoy or s["f"] != "bici" or not s.get("p") or s.get("e") == "no":
            continue
        e = {"d": s["d"], "n": s["n"], "p": pasos(s["p"])}
        ya = next((x for x in libres if all(x[k] == e[k] for k in e)), None)
        if ya:
            libres.remove(ya)
        elif s.get("e") != "si":
            nuevas.append(e)
    return nuevas, libres


def pon_ftp(w):
    """El FTP de ahora y desde qué día: una salida de hace meses se mide con el que tenías entonces."""
    antes, hoy = bd.leer("ftp"), _hoy()
    h = [x for x in bd.leer("ftps") or ([["", antes]] if antes else []) if x[0] != hoy]
    if w and (not h or h[-1][1] != w):
        h.append([hoy, w])
    bd.guardar("ftps", h)
    bd.guardar("ftp", w)


def estado(plan, g):
    """Para la página: cuándo se envió y si el plan ha cambiado desde entonces."""
    return g and {"cuando": g["cuando"], "ftp": g.get("ftp"), "cambios": sum(map(len, _falta(plan, g["e"])))}


def enviar(quitar=False):
    g = bd.leer("rodillo") or {"e": []}
    nuevas, sobran = _falta(None if quitar else bd.leer("plan"), g["e"])
    quedan, ftp = [e for e in g["e"] if e["d"] >= _hoy()], None if quitar else intervals.ftp()
    if ftp and not bd.leer("ftp"):
        pon_ftp(ftp)
    if nuevas:
        r = intervals.crear([{"category": "WORKOUT", "type": "Ride", "indoor": True, "start_date_local": e["d"] + "T00:00:00",
                              "name": e["n"], "description": e["p"]} for e in nuevas])
        quedan += [{**e, "id": x["id"]} for e, x in zip(nuevas, r, strict=True)]
        bd.guardar("rodillo", {"cuando": _hoy(), "ftp": ftp, "e": quedan})      # antes de borrar: si se corta aquí, la próxima vez se termina
    if sobran:
        intervals.borrar([e["id"] for e in sobran])
        quedan = [e for e in quedan if e not in sobran]
    bd.guardar("rodillo", None if quitar else {"cuando": _hoy(), "ftp": ftp, "e": quedan})
    return {"nuevas": len(nuevas), "quitadas": len(sobran)}
