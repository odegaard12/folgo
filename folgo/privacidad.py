"""Tus datos son tuyos: llevártelos en un zip abierto o borrarlos de verdad."""
import csv
import io
import json
import os
import shutil
import tempfile
import zipfile

from . import bd, conexiones, config, unir

GRUPOS = ("strava", "intervals", "archivo", "hevy", "bienestar")
TABLAS = {"actividades": "actividad", "registros": "origen", "ejercicios": "fuerza", "sueno_y_cuerpo": "bienestar",
          "correcciones": "correccion", "detalles": "detalle"}
AJUSTES = ("metas", "cita", "plan", "semanas", "molestia", "habitos", "ftp", "ftps", "reglas", "manda", "equipo")
LEEME = """Todo lo que Folgo guarda de ti, en CSV (texto separado por comas, UTF-8).

actividades      una fila por entreno, con lo repetido ya unido
registros        lo que llegó de cada fuente, sin tocar
ejercicios       series, repeticiones y kilos
sueno_y_cuerpo   sueño en segundos, pulso en reposo, HRV, pasos y peso por día
correcciones     lo que cambiaste a mano y tus notas
detalles         kilómetro a kilómetro y series de pulso, ritmo, altitud y vatios (en JSON)
ajustes.json     objetivos, próxima cita, plan de entreno, molestias, lo de cada día, FTP, reglas de deporte y nombres de tu material

La columna «traza» es la ruta en formato «encoded polyline».
No van la contraseña ni las claves de tus fuentes. Ojo: las rutas pueden enseñar dónde vives.
"""


class NoSePuede(Exception):
    """El mensaje es para enseñarlo tal cual."""


def exportar():
    """Ruta de un zip temporal. Se escribe fila a fila: el detalle de años no cabe en la memoria de una Raspberry."""
    fd, ruta = tempfile.mkstemp(suffix=".zip", prefix="salida-", dir=config.DATOS)
    try:
        with os.fdopen(fd, "wb") as f, zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z, bd.abrir() as c:
            z.writestr("LEEME.txt", LEEME)
            for nombre, tabla in TABLAS.items():
                filas = c.execute(f"SELECT * FROM {tabla}")
                with z.open(nombre + ".csv", "w") as crudo, io.TextIOWrapper(crudo, "utf-8-sig", newline="") as t:
                    w = csv.writer(t)
                    w.writerow(d[0] for d in filas.description)
                    w.writerows([_celda(v) for v in f] for f in filas)
            z.writestr("ajustes.json", json.dumps({k: bd.leer(k) for k in AJUSTES}, ensure_ascii=False, indent=1))
    except BaseException:
        os.unlink(ruta)
        raise
    return ruta


def _celda(v):
    """Un entreno que se llame «=...» no puede acabar siendo una fórmula al abrir la tabla."""
    return "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v


def limpiar():
    """Descargas que se quedaron a medias."""
    for p in config.DATOS.glob("salida-*.zip"):
        p.unlink(missing_ok=True)


def _vaciar(sentencias):
    with bd.abrir() as c:
        c.execute("PRAGMA secure_delete=ON")       # sobrescribe: que no se pueda recuperar del fichero
        for s, *v in sentencias:
            c.execute(s, v)


def _compactar():
    with bd.abrir() as c:
        c.isolation_level = None
        c.execute("VACUUM")
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def borrar(que):
    """Un grupo de datos, o «todo». Lo que seguiría llegando solo se desconecta antes; si no se puede, no se borra.
    Devuelve el aviso de Strava si allí hay que quitar el permiso a mano."""
    if que != "todo" and que not in GRUPOS:
        raise NoSePuede("Eso no se puede borrar.")
    vienen = {"bienestar": ["intervals"], "todo": list(conexiones.CAMPOS), "archivo": []}.get(que, [que])
    fijas = [conexiones.NOMBRE[f] for f in vienen if f in conexiones.DEL_SERVIDOR]
    if fijas:
        raise NoSePuede(f"{' y '.join(fijas)}: la clave está en el fichero .env del servidor y los datos volverían solos. "
                        "Quítala de ahí, reinicia Folgo y borra después.")
    puestas = [f for f, e in conexiones.estado().items() if e]
    if que == "bienestar" and "intervals" in puestas:
        raise NoSePuede("Desconecta antes intervals.icu: si no, volverían a llegar.")
    avisos = [conexiones.quitar(f) for f in vienen if f in puestas]
    conexiones.olvidar_estado(que)
    if que == "todo":
        _vaciar([(f"DELETE FROM {t}",) for t in TABLAS.values()]
                + [("DELETE FROM ajuste WHERE clave NOT IN ('clave','totp','demo')",)])
        conexiones.aplicar()
    elif que == "hevy":
        _vaciar([("DELETE FROM fuerza",)])
    elif que == "bienestar":
        _vaciar([("DELETE FROM bienestar",)])
        bd.guardar("molestia", None)
    else:
        _vaciar([(f"DELETE FROM {t} WHERE fuente=?", que) for t in ("origen", "detalle", "correccion")])
        if que == "strava":
            bd.guardar("equipo", None)
        if que == "archivo":
            bd.guardar("importacion", None)
        if bd.leer("manda") == que:
            bd.guardar("manda", None)              # si no, no se vería ninguna actividad
    (config.DATOS / "copia.db").unlink(missing_ok=True)
    shutil.rmtree(config.DATOS / "copias", ignore_errors=True)      # ahí seguiría lo que se acaba de borrar
    unir.recalcular()
    _compactar()                                   # al final: hasta aquí se siguen quitando nombres y rutas
    return next(filter(None, avisos), None)
