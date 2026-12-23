"""SQLite: lo que llega de cada fuente se guarda tal cual; las actividades unidas se recalculan."""
import contextlib
import json
import os
import shutil
import sqlite3
from datetime import date

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS origen(
  fuente TEXT NOT NULL, id TEXT NOT NULL, inicio TEXT NOT NULL, deporte TEXT NOT NULL, nombre TEXT,
  seg INTEGER, total INTEGER, km REAL, desnivel REAL, kcal INTEGER, pulso INTEGER, pulso_max INTEGER,
  carga REAL, traza TEXT, aparato TEXT, PRIMARY KEY(fuente, id));
CREATE INDEX IF NOT EXISTS origen_inicio ON origen(inicio);
CREATE TABLE IF NOT EXISTS actividad(
  id TEXT PRIMARY KEY, inicio TEXT NOT NULL, deporte TEXT NOT NULL, nombre TEXT, seg INTEGER, km REAL,
  desnivel REAL, kcal INTEGER, pulso INTEGER, pulso_max INTEGER, carga REAL, traza TEXT,
  origenes TEXT NOT NULL, dudas TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS correccion(fuente TEXT, id TEXT, cambios TEXT NOT NULL, PRIMARY KEY(fuente, id));
CREATE TABLE IF NOT EXISTS detalle(fuente TEXT, id TEXT, resumen TEXT, series TEXT, latidos TEXT,
  PRIMARY KEY(fuente, id));
CREATE TABLE IF NOT EXISTS bienestar(
  dia TEXT PRIMARY KEY, sueno INTEGER, ligero INTEGER, profundo INTEGER, rem INTEGER, reposo INTEGER,
  hrv REAL, pasos INTEGER, peso REAL, fondo REAL, fatiga REAL);
CREATE TABLE IF NOT EXISTS fuerza(
  sesion TEXT, dia TEXT, ejercicio TEXT, peso REAL, reps INTEGER, volumen REAL,
  seg INTEGER, series TEXT, PRIMARY KEY(sesion, ejercicio));
CREATE TABLE IF NOT EXISTS ajuste(clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sesion(
  huella TEXT PRIMARY KEY, creada INTEGER, vista INTEGER, caduca INTEGER, metodo TEXT, aparato TEXT);
CREATE TABLE IF NOT EXISTS intento(cuando INTEGER, ip TEXT);
"""


@contextlib.contextmanager
def abrir():
    """Conexión con transacción: confirma al salir bien, deshace si hay error y siempre cierra."""
    config.DATOS.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(config.DATOS / "folgo.db", timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA synchronous=NORMAL")  # con WAL no corrompe y cuida las tarjetas SD
    try:
        with c:
            yield c
    finally:
        c.close()


def copia():
    """Copia entera y coherente aunque Folgo esté funcionando. Lleva las claves guardadas y los datos: a buen recaudo."""
    d = config.DATOS / "copia.db"
    d.unlink(missing_ok=True)
    with abrir() as c:
        c.execute("VACUUM INTO ?", (str(d),))
    d.chmod(0o600)
    return d


def copias():
    """Días de los que hay copia automática, del más viejo al más nuevo."""
    return sorted(p.stem[6:] for p in (config.DATOS / "copias").glob("folgo-????-??-??.db"))


def copia_del_dia(hoy=None):
    """Una al día y se quedan las siete últimas. Van en el mismo disco: salvan de un error, no de una avería."""
    hoy, d = hoy or date.today().isoformat(), config.DATOS / "copias"
    if hoy in copias():
        return
    d.mkdir(mode=0o700, exist_ok=True)
    if shutil.disk_usage(d).free < 5 * (config.DATOS / "folgo.db").stat().st_size:
        raise OSError("no queda sitio en el disco")
    nueva = d / "nueva.db"             # hasta que no está entera no lleva nombre de copia
    nueva.unlink(missing_ok=True)
    with abrir() as c:
        c.execute("VACUUM INTO ?", (str(nueva),))
    nueva.chmod(0o600)
    nueva.replace(d / f"folgo-{hoy}.db")
    for viejo in copias()[:-7]:
        (d / f"folgo-{viejo}.db").unlink()


def recuperar(dia):
    """Vuelve a los datos de ese día sin parar Folgo. La contraseña y las conexiones se quedan como están ahora."""
    if dia not in copias():
        raise ValueError(f"No hay copia de ese día. Hay de: {', '.join(copias()) or 'ninguno'}")
    d = config.DATOS / "copias"
    with contextlib.closing(sqlite3.connect(f"file:{d / f'folgo-{dia}.db'}?mode=ro", uri=True)) as vieja:
        if vieja.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Esa copia está estropeada. No se ha cambiado nada.")
        copia().replace(d / "antes-de-recuperar.db")
        queda = {k: leer(k) for k in ("clave", "totp", "claves", "strava_refresco")}
        with contextlib.closing(sqlite3.connect(config.DATOS / "folgo.db", timeout=30)) as c:
            vieja.backup(c)
    preparar()
    for k, v in queda.items():
        guardar(k, v)
    with abrir() as c:
        c.execute("DELETE FROM sesion")            # una sesión cerrada desde entonces no puede volver a valer


def preparar():
    os.umask(0o077)  # la base guarda datos de salud y el permiso de Strava
    with abrir() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(ESQUEMA)
        if "latidos" not in [r["name"] for r in c.execute("PRAGMA table_info(detalle)")]:  # bases de la 1.0
            c.execute("ALTER TABLE detalle ADD COLUMN latidos TEXT")
            c.execute("ALTER TABLE fuerza ADD COLUMN seg INTEGER")
            c.execute("ALTER TABLE fuerza ADD COLUMN series TEXT")
            c.execute("DELETE FROM ajuste WHERE clave='estado'")   # obliga a una pasada entera, que rellena lo nuevo


def leer(clave, defecto=None):
    with abrir() as c:
        f = c.execute("SELECT valor FROM ajuste WHERE clave=?", (clave,)).fetchone()
    return json.loads(f[0]) if f else defecto


def guardar(clave, valor):
    with abrir() as c:
        if valor is None:
            c.execute("DELETE FROM ajuste WHERE clave=?", (clave,))
        else:
            c.execute("INSERT OR REPLACE INTO ajuste VALUES(?,?)", (clave, json.dumps(valor, ensure_ascii=False)))


DIA = ("dia", "sueno", "ligero", "profundo", "rem", "reposo", "hrv", "pasos", "peso", "fondo", "fatiga")


def guardar_bienestar(filas, completa=False):
    """Un hueco nunca borra lo que había. Con «completa» además se respeta lo ya guardado y solo se rellena."""
    gana, pierde = ("{0}", "excluded.{0}") if completa else ("excluded.{0}", "{0}")
    pone = [f"{k}=COALESCE({gana.format(k)},{pierde.format(k)})" for k in DIA[5:]]
    # el sueño va en bloque: no se mezclan las fases de un reloj con el total de otro
    manda = "bienestar.sueno" if completa else "excluded.sueno"
    otro = ("bienestar", "excluded") if completa else ("excluded", "bienestar")
    pone += [f"{k}=CASE WHEN {manda} IS NOT NULL THEN {otro[0]}.{k} ELSE {otro[1]}.{k} END" for k in DIA[1:5]]
    with abrir() as c:
        c.executemany(f"INSERT INTO bienestar({','.join(DIA)}) VALUES({','.join(':' + k for k in DIA)}) "
                      f"ON CONFLICT(dia) DO UPDATE SET {','.join(pone)}", [{k: f.get(k) for k in DIA} for f in filas])


CAMPOS = ("fuente", "id", "inicio", "deporte", "nombre", "seg", "total", "km", "desnivel", "kcal",
          "pulso", "pulso_max", "carga", "traza", "aparato")


def guardar_origen(filas):
    """Inserta o actualiza. Un dato que ahora llega vacío no borra el que ya había."""
    pone = ",".join(f"{k}=COALESCE(excluded.{k},{k})" for k in CAMPOS[2:])
    with abrir() as c:
        c.executemany(
            f"INSERT INTO origen({','.join(CAMPOS)}) VALUES({','.join(':' + k for k in CAMPOS)}) "
            f"ON CONFLICT(fuente,id) DO UPDATE SET {pone}",
            [{k: f.get(k) for k in CAMPOS} for f in filas])
