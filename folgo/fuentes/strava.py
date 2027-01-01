"""Strava: API oficial, solo lectura."""
import base64
import json

from .. import bd, config
from ..rutas import se_paso
from . import Limite, SinPermiso, pedir, reducir, utc

API = "https://www.strava.com/api/v3"
SERIES = "time,distance,latlng,altitude,heartrate,velocity_smooth,cadence,watts"
POR_CICLO = 25       # detalles por ciclo: caben de sobra en 100 lecturas cada 15 min
SERIES_POR_CICLO = 5


def activa():
    return bool(config.STRAVA_ID and config.STRAVA_SECRETO and (bd.leer("strava_refresco") or config.STRAVA_REFRESCO))


def canjear(**datos):
    t, _ = pedir("https://www.strava.com/oauth/token",
                 datos={"client_id": config.STRAVA_ID, "client_secret": config.STRAVA_SECRETO, **datos})
    bd.guardar("strava_refresco", t["refresh_token"])  # Strava lo rota: el anterior deja de valer
    return t["access_token"]


def token():
    try:
        return canjear(grant_type="refresh_token", refresh_token=bd.leer("strava_refresco") or config.STRAVA_REFRESCO)
    except RuntimeError as e:
        if str(e) == "HTTP 400":         # así contesta Strava cuando se le ha quitado el permiso: esperar no lo arregla
            raise SinPermiso("400") from None
        raise


def revocar():
    """Le dice a Strava que Folgo ya no tiene permiso. Olvidar la clave aquí no basta: allí seguiría autorizado."""
    par = base64.b64encode(f"{config.STRAVA_ID}:{config.STRAVA_SECRETO}".encode()).decode()
    pedir("https://www.strava.com/oauth/revoke", datos={"token": bd.leer("strava_refresco"), "token_type_hint": "refresh_token"},
          cabeceras={"Authorization": "Basic " + par})


def _get(tok, ruta, **p):
    d, cab = pedir(API + ruta, p, {"Authorization": "Bearer " + tok})
    uso, tope = cab.get("X-ReadRateLimit-Usage"), cab.get("X-ReadRateLimit-Limit")
    lleno = False
    if uso and tope:
        lleno = any(int(u) >= int(t) * 0.8 for u, t in zip(uso.split(","), tope.split(",")))
    return d, lleno


def fila(a):
    seg = a.get("moving_time") or a.get("elapsed_time") or 0
    return {"fuente": "strava", "id": str(a["id"]), "inicio": a["start_date_local"][:19], "nombre": a.get("name"),
            "deporte": a.get("sport_type") or a.get("type") or "Workout", "seg": seg,
            "total": a.get("elapsed_time") or seg, "km": round((a.get("distance") or 0) / 1000, 3) or None,
            "desnivel": a.get("total_elevation_gain") or None, "kcal": round(a.get("calories") or 0) or None,
            "pulso": round(a.get("average_heartrate") or 0) or None,
            "pulso_max": round(a.get("max_heartrate") or 0) or None,
            "traza": (a.get("map") or {}).get("summary_polyline") or None, "aparato": a.get("device_name"),
            "utc": utc(a.get("start_date")), "equipo": a.get("gear_id") or None,
            "prueba": int(a.get("workout_type") in (1, 11))}      # marcada como carrera, a pie o en bici


def resumen(d):
    """Del detalle solo se guarda lo que el panel enseña."""
    return {"esfuerzos": [[e["name"], e["distance"], e["moving_time"]] for e in d.get("best_efforts") or []],
            "parciales": [[s["distance"], s["moving_time"], s.get("average_heartrate"), s.get("elevation_difference")]
                          for s in d.get("splits_metric") or []]}


def sincronizar(completa=False):
    tok = token()
    vistos, pagina = [], 1
    while True:
        lista, _ = _get(tok, "/athlete/activities", per_page=200 if completa else 50, page=pagina)
        vistos += [fila(a) for a in lista]
        if not completa or not lista:    # una página corta no es la última: Strava solo avisa del final con una vacía
            break
        pagina += 1
    fuera = bd.recortadas("strava", vistos)     # sus parciales, récords y serie se vuelven a pedir
    bd.guardar_origen(vistos)
    with bd.abrir() as c:
        if completa and vistos:  # lo borrado en Strava también se borra aquí; una lista vacía es más un fallo que un borrado
            idas = {r[0] for r in c.execute("SELECT id FROM origen WHERE fuente='strava'")} - {f["id"] for f in vistos}
            c.executemany("DELETE FROM origen WHERE fuente='strava' AND id=?", [(i,) for i in idas])
            fuera += idas
        c.executemany("DELETE FROM detalle WHERE fuente='strava' AND id=?", [(i,) for i in fuera])
    _equipo(tok, completa)
    _detalles(tok)
    _series_que_faltan(tok)
    return len(vistos)


def _equipo(tok, completa):
    """Nombre y kilómetros de cada zapatilla y cada bici. Lo retirado ya no cambia: se pide una sola vez."""
    hay = bd.leer("equipo", {})
    with bd.abrir() as c:
        usados = [r[0] for r in c.execute("SELECT DISTINCT equipo FROM origen WHERE fuente='strava' AND equipo IS NOT NULL")]
    faltan = [i for i in usados if i not in hay or (completa and not hay[i][2])]
    for i in faltan[:POR_CICLO]:
        try:
            d, lleno = _get(tok, f"/gear/{i}")
        except Limite:
            break
        except RuntimeError as e:
            if not str(e).startswith("HTTP 4"):
                break
            hay.setdefault(i, ["", 0, True])      # ya no existe: se apunta sin nombre para no volver a pedirlo
            continue
        nombre = d.get("name") or f"{d.get('brand_name') or ''} {d.get('model_name') or ''}".strip()
        hay[i] = [nombre, round((d.get("distance") or 0) / 1000, 1), bool(d.get("retired"))]
        if lleno:
            break
    if faltan:
        bd.guardar("equipo", hay)


def _detalles(tok):
    """La lista no trae calorías ni mejores esfuerzos: se piden poco a poco, primero lo reciente."""
    with bd.abrir() as c:
        faltan = [r[0] for r in c.execute(
            "SELECT o.id FROM origen o LEFT JOIN detalle d ON d.fuente='strava' AND d.id=o.id "
            "WHERE o.fuente='strava' AND d.resumen IS NULL ORDER BY o.inicio DESC LIMIT ?", (POR_CICLO,))]
    for i in faltan:
        try:
            d, lleno = _get(tok, f"/activities/{i}")
        except Limite:
            return
        except RuntimeError:
            continue
        bd.guardar_origen([fila(d)])
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,resumen) VALUES('strava',?,?) "
                      "ON CONFLICT(fuente,id) DO UPDATE SET resumen=excluded.resumen", (i, json.dumps(resumen(d))))
        if lleno:
            return


def _series_que_faltan(tok):
    """Las zonas de pulso salen de la serie completa. Solo se pide si ningún otro registro de esa actividad la tiene."""
    with bd.abrir() as c:
        # un archivo sin pulso tampoco sirve: Strava puede tenerlo
        hay = {(r[0], r[1]): r[2:] for r in c.execute(
            "SELECT fuente,id,fin,metros FROM detalle WHERE series IS NOT NULL AND (fuente='strava' OR latidos IS NULL OR latidos<>'{}')")}
        estan = {r[0]: r[1] for r in c.execute("SELECT id,total FROM origen WHERE fuente='strava'")}
        # la de un reloj que siguió grabando no sirve: la buena es la de Strava, que ya está recortada
        sirve = lambda x, i, km: x in hay and (x[0] == "strava" or not se_paso(*hay[x], estan[i], km))
        # la del rodillo se pide siempre: es la que trae los vatios, aunque el pulso venga en la del reloj
        faltan = [i for r in c.execute("SELECT origenes,km,deporte FROM actividad WHERE pulso IS NOT NULL OR deporte='VirtualRide' ORDER BY inicio DESC")
                  for f, i in json.loads(r[0]) if f == "strava" and i in estan
                  and ((f, i) not in hay if r[2] == "VirtualRide" else not any(sirve(tuple(x), i, r[1]) for x in json.loads(r[0])))]
    for i in faltan[:SERIES_POR_CICLO]:
        try:
            s, lleno = _series(tok, i)
        except Limite:
            return
        except RuntimeError as e:
            if not str(e).startswith("HTTP 4"):
                return                     # Strava está mal ahora mismo: otro día
            s, lleno = {}, False           # no la tiene: se apunta vacía para no volver a pedirla
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,series) VALUES('strava',?,?) "
                      "ON CONFLICT(fuente,id) DO UPDATE SET series=excluded.series", (i, json.dumps(reducir(s))))
        if lleno:
            return


def _series(tok, i):
    d, lleno = _get(tok, f"/activities/{int(i)}/streams", keys=SERIES, key_by_type="true")
    return {k: v["data"] for k, v in d.items()}, lleno


def series(i):
    return _series(token(), i)[0]


__all__ = ["activa", "canjear", "series", "sincronizar", "SinPermiso"]
