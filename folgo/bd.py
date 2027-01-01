"""SQLite: lo que llega de cada fuente se guarda tal cual; las actividades unidas se recalculan."""
import contextlib
import json
import os
import shutil
import sqlite3
from datetime import date, datetime

from . import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS origen(
  fuente TEXT NOT NULL, id TEXT NOT NULL, inicio TEXT NOT NULL, deporte TEXT NOT NULL, nombre TEXT,
  seg INTEGER, total INTEGER, km REAL, desnivel REAL, kcal INTEGER, pulso INTEGER, pulso_max INTEGER,
  carga REAL, traza TEXT, aparato TEXT, utc INTEGER, equipo TEXT, prueba INTEGER, PRIMARY KEY(fuente, id));
CREATE INDEX IF NOT EXISTS origen_inicio ON origen(inicio);
CREATE TABLE IF NOT EXISTS actividad(
  id TEXT PRIMARY KEY, inicio TEXT NOT NULL, deporte TEXT NOT NULL, nombre TEXT, seg INTEGER, km REAL,
  desnivel REAL, kcal INTEGER, pulso INTEGER, pulso_max INTEGER, carga REAL, traza TEXT,
  origenes TEXT NOT NULL, dudas TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS correccion(fuente TEXT, id TEXT, cambios TEXT NOT NULL, PRIMARY KEY(fuente, id));
CREATE TABLE IF NOT EXISTS detalle(fuente TEXT, id TEXT, resumen TEXT, series TEXT, latidos TEXT, fin INTEGER, metros REAL, coche TEXT,
  potencia TEXT, PRIMARY KEY(fuente, id));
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
    try:
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA synchronous=NORMAL")  # con WAL no corrompe y cuida las tarjetas SD
        with c:
            yield c
    finally:
        c.close()


def copia(d=None):
    """Copia entera y coherente aunque Folgo esté funcionando. Lleva las claves guardadas y los datos: a buen recaudo."""
    d = d or config.DATOS / "copia.db"
    d.unlink(missing_ok=True)
    with abrir() as c:
        c.execute("VACUUM INTO ?", (str(d),))
    with contextlib.closing(sqlite3.connect(d)) as c, c:     # una sesión cerrada después no puede volver con la copia
        c.execute("DELETE FROM sesion")
        c.execute("DELETE FROM intento")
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
    copia(d / "nueva.db").replace(d / f"folgo-{hoy}.db")       # hasta que no está entera no lleva nombre de copia
    for viejo in copias()[:-7]:
        (d / f"folgo-{viejo}.db").unlink()


def deshacer():
    """Lo que había antes de cada recuperación, de lo más viejo a lo más nuevo. También se puede recuperar."""
    return sorted(p.stem for p in (config.DATOS / "copias").glob("antes-de-recuperar*.db"))


def recuperar(dia):
    """Vuelve a los datos de ese día sin parar Folgo. La contraseña y las conexiones se quedan como están ahora.
    Devuelve dónde ha quedado lo que había. Si la base de ahora no se puede leer, se aparta entera y vale todo lo de la copia."""
    d = config.DATOS / "copias"
    if dia not in copias() + deshacer():
        raise ValueError(f"No hay copia de ese día. Hay de: {', '.join(copias() + deshacer()) or 'ninguno'}")
    cual = d / (f"folgo-{dia}.db" if dia in copias() else f"{dia}.db")
    with contextlib.closing(sqlite3.connect(f"file:{cual}?mode=ro", uri=True)) as vieja:
        try:
            sana = vieja.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        except sqlite3.DatabaseError:
            sana = False
        if not sana:
            raise ValueError("Esa copia está estropeada. No se ha cambiado nada.")
        ahora, queda = datetime.now().strftime("%Y%m%d-%H%M%S-%f"), {}
        antes = d / f"antes-de-recuperar-{ahora}.db"
        try:
            copia(antes)
            queda = {k: leer(k) for k in ("clave", "totp", "claves", "strava_refresco")}
        except sqlite3.OperationalError:       # ocupada o sin sitio: no está rota
            raise
        except sqlite3.DatabaseError:
            antes.unlink(missing_ok=True)
            antes = d / f"estropeada-{ahora}.db"
            for f in ("", "-wal", "-shm"):
                if (p := config.DATOS / f"folgo.db{f}").exists():
                    p.replace(f"{antes}{f}")
        with contextlib.closing(sqlite3.connect(config.DATOS / "folgo.db", timeout=30)) as c:
            vieja.backup(c)
    preparar()
    for k, v in queda.items():
        guardar(k, v)
    with abrir() as c:
        c.execute("DELETE FROM sesion")            # una sesión cerrada desde entonces no puede volver a valer
    for viejo in deshacer()[:-5]:
        if viejo != dia:
            (d / f"{viejo}.db").unlink()
    return antes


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
        if "utc" not in [r["name"] for r in c.execute("PRAGMA table_info(origen)")]:       # bases hasta la 1.4
            c.execute("ALTER TABLE origen ADD COLUMN utc INTEGER")
            c.execute("UPDATE origen SET utc=CAST(substr(id,2) AS INTEGER) WHERE fuente='archivo'")
        if "equipo" not in [r["name"] for r in c.execute("PRAGMA table_info(origen)")]:    # bases hasta la 1.5
            c.execute("ALTER TABLE origen ADD COLUMN equipo TEXT")
            c.execute("UPDATE ajuste SET valor=json_remove(valor,'$.strava.completa') WHERE clave='estado'")   # lo rellena una pasada entera
        if "prueba" not in [r["name"] for r in c.execute("PRAGMA table_info(origen)")]:    # bases hasta la 1.7.16
            c.execute("ALTER TABLE origen ADD COLUMN prueba INTEGER")
            c.execute("UPDATE ajuste SET valor=json_remove(valor,'$.strava.completa') WHERE clave='estado'")
        if "fin" not in [r["name"] for r in c.execute("PRAGMA table_info(detalle)")]:       # bases hasta la 1.7
            c.execute("ALTER TABLE detalle ADD COLUMN fin INTEGER")
            c.execute("ALTER TABLE detalle ADD COLUMN metros REAL")
            c.execute("DROP INDEX IF EXISTS detalle_latidos")
        if "coche" not in [r["name"] for r in c.execute("PRAGMA table_info(detalle)")]:     # bases hasta la 1.7.11
            c.execute("ALTER TABLE detalle ADD COLUMN coche TEXT")
            c.execute("DROP INDEX IF EXISTS detalle_latidos")
        if "potencia" not in [r["name"] for r in c.execute("PRAGMA table_info(detalle)")]:  # bases hasta la 1.14
            c.execute("ALTER TABLE detalle ADD COLUMN potencia TEXT")
            c.execute("DROP INDEX IF EXISTS detalle_latidos")
        # sin esto, abrir el panel leía las series enteras (casi toda la base) para llegar a estas columnas
        c.execute("CREATE INDEX IF NOT EXISTS detalle_latidos ON detalle(fuente,id,latidos,fin,metros,coche,potencia) WHERE latidos IS NOT NULL")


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
    if completa:                 # los pasos solo crecen: el día en que se pidió la exportación venía a medias
        pone[DIA[5:].index("pasos")] = "pasos=COALESCE(MAX(pasos,excluded.pasos),pasos,excluded.pasos)"
    # el sueño va en bloque: no se mezclan las fases de un reloj con el total de otro
    manda = "bienestar.sueno" if completa else "excluded.sueno"
    otro = ("bienestar", "excluded") if completa else ("excluded", "bienestar")
    pone += [f"{k}=CASE WHEN {manda} IS NOT NULL THEN {otro[0]}.{k} ELSE {otro[1]}.{k} END" for k in DIA[1:5]]
    with abrir() as c:
        c.executemany(f"INSERT INTO bienestar({','.join(DIA)}) VALUES({','.join(':' + k for k in DIA)}) "
                      f"ON CONFLICT(dia) DO UPDATE SET {','.join(pone)}", [{k: f.get(k) for k in DIA} for f in filas])


CAMPOS = ("fuente", "id", "inicio", "deporte", "nombre", "seg", "total", "km", "desnivel", "kcal",
          "pulso", "pulso_max", "carga", "traza", "aparato", "utc", "equipo", "prueba")


def recortadas(fuente, filas):
    """Las que ya estaban y llegan con otra duración o distancia: su detalle ya no vale. Se mira antes de guardarlas."""
    with abrir() as c:
        habia = {r["id"]: r for r in c.execute("SELECT id,seg,km FROM origen WHERE fuente=?", (fuente,))}
    return [f["id"] for f in filas if (v := habia.get(f["id"]))
            and (abs((v["seg"] or 0) - f["seg"]) > 5 or abs((v["km"] or 0) - (f["km"] or 0)) > 0.02)]


def guardar_origen(filas):
    """Inserta o actualiza. Un dato que ahora llega vacío no borra el que ya había."""
    # el FIT de un deporte que el reloj no conoce llega como «Workout»: no quita el que ya se sabía por otro fichero
    dep = "CASE WHEN excluded.fuente='archivo' AND excluded.deporte='Workout' THEN deporte ELSE excluded.deporte END"
    especial = {"deporte": dep, "equipo": "excluded.equipo", "prueba": "excluded.prueba"}      # lo que quitas en Strava, aquí también
    pone = ",".join(f"{k}={especial.get(k, f'COALESCE(excluded.{k},{k})')}" for k in CAMPOS[2:])
    with abrir() as c:
        c.executemany(
            f"INSERT INTO origen({','.join(CAMPOS)}) VALUES({','.join(':' + k for k in CAMPOS)}) "
            f"ON CONFLICT(fuente,id) DO UPDATE SET {pone}",
            [{k: f.get(k) for k in CAMPOS} for f in filas])
