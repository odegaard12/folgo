import contextlib
import csv
import io
import runpy
import shutil
import sqlite3
import unittest
import zipfile
from unittest import mock

from starlette.testclient import TestClient

from folgo import acceso, app, bd, conexiones, config, privacidad, sincro, subida, unir
from folgo.fuentes import SinPermiso, strava

CLAVE = "una-clave-de-prueba"
O = {"origin": "http://localhost:8080"}


def registro(fuente, i, dia):
    return {"fuente": fuente, "id": i, "inicio": f"2026-04-{dia:02d}T10:00:00", "deporte": "Run", "nombre": "Rodaje, suave",
            "seg": 3600, "total": 3600, "km": 10.0}


class MisDatos(unittest.TestCase):
    def setUp(self):
        bd.preparar()
        with bd.abrir() as c:
            for t in ("intento", "sesion", "ajuste", "origen", "detalle", "correccion", "fuerza", "bienestar"):
                c.execute(f"DELETE FROM {t}")
            c.execute("INSERT INTO fuerza(sesion,dia,ejercicio) VALUES('s','2026-04-01','Remo')")
            c.execute("INSERT INTO detalle(fuente,id,resumen) VALUES('strava','1','{}')")
            c.execute("INSERT INTO correccion VALUES('strava','1','{}')")
        bd.guardar_bienestar([{"dia": "2026-04-01", "sueno": 25000}])
        bd.guardar_origen([registro("strava", "1", 1), registro("intervals", "i2", 2), registro("archivo", "3", 3)])
        acceso.poner_clave(CLAVE)
        self.addCleanup(conexiones.aplicar)
        self.addCleanup(bd.guardar, "claves", None)
        self.c = TestClient(app.crear(), base_url="http://localhost:8080", follow_redirects=False)
        unir.recalcular()
        self.assertEqual(self.c.post("/acceso", json={"clave": CLAVE}, headers=O).status_code, 200)

    def borrar(self, que, clave=CLAVE):
        return self.c.post("/api/borrar", json={"que": que, "clave": clave}, headers=O)

    def cuenta(self, tabla):
        with bd.abrir() as c:
            return c.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]

    def test_descargar_lo_mio_sin_claves(self):
        bd.guardar("claves", {"hevy": {"clave": "SECRETO-H"}})
        bd.guardar("strava_refresco", "SECRETO-R")
        r = self.c.get("/api/mis-datos")
        self.assertEqual((r.status_code, r.headers["content-type"]), (200, "application/zip"))
        z = zipfile.ZipFile(io.BytesIO(r.content))
        filas = list(csv.DictReader(io.StringIO(z.read("registros.csv").decode("utf-8-sig"))))
        self.assertEqual({(f["fuente"], f["nombre"]) for f in filas},
                         {(f, "Rodaje, suave") for f in ("strava", "intervals", "archivo")})
        junto = b"".join(z.read(n) for n in z.namelist())
        self.assertNotIn(b"SECRETO", junto)
        self.assertNotIn(bd.leer("clave")["resumen"].encode(), junto)
        self.assertEqual(list(config.DATOS.glob("salida-*")), [], "el zip no se queda en el servidor")

    def test_una_copia_al_dia_y_quedan_siete(self):
        shutil.rmtree(config.DATOS / "copias", ignore_errors=True)
        for d in range(1, 10):
            bd.copia_del_dia(f"2026-04-{d:02d}")
        bd.copia_del_dia("2026-04-09")
        self.assertEqual(bd.copias(), [f"2026-04-{d:02d}" for d in range(3, 10)])
        with mock.patch("shutil.disk_usage", return_value=mock.Mock(free=10)), self.assertRaises(OSError):
            bd.copia_del_dia("2026-04-10")
        self.assertEqual(len(bd.copias()), 7, "sin sitio no se toca lo que hay")

    def test_recuperar_devuelve_los_datos_y_no_la_contrasena_vieja(self):
        shutil.rmtree(config.DATOS / "copias", ignore_errors=True)
        bd.copia_del_dia("2026-04-01")
        with bd.abrir() as c:
            c.execute("DELETE FROM origen")
        acceso.poner_clave("otra-clave-de-prueba")
        bd.guardar("strava_refresco", "el-de-ahora")
        ahora = bd.leer("clave")
        with self.assertRaises(ValueError):
            bd.recuperar("2026-04-02")
        self.assertEqual(self.cuenta("origen"), 0)
        bd.recuperar("2026-04-01")
        self.assertEqual((self.cuenta("origen"), self.cuenta("sesion")), (3, 0))
        self.assertEqual((bd.leer("clave"), bd.leer("strava_refresco")), (ahora, "el-de-ahora"))
        antes, = bd.deshacer()
        bd.recuperar(antes)
        self.assertEqual(self.cuenta("origen"), 0, "recuperar se puede deshacer")
        bd.recuperar("2026-04-01")
        self.assertEqual(len(bd.deshacer()), 3, "ninguna recuperación pisa lo guardado por la anterior")
        (config.DATOS / "copias" / "folgo-2026-04-01.db").write_bytes(b"SQLite format 3\0" + b"x" * 9000)
        with self.assertRaises((ValueError, sqlite3.DatabaseError)):
            bd.recuperar("2026-04-01")
        self.assertEqual(self.cuenta("origen"), 3, "una copia rota no cambia nada")

    def test_recuperar_con_la_base_rota(self):
        shutil.rmtree(config.DATOS / "copias", ignore_errors=True)
        bd.copia_del_dia("2026-04-01")
        for f in ("-wal", "-shm"):
            (config.DATOS / f"folgo.db{f}").unlink(missing_ok=True)
        (config.DATOS / "folgo.db").write_bytes(b"\0" * 9000)
        with mock.patch("sys.argv", ["folgo", "recuperar", "2026-04-01"]), mock.patch("builtins.print"):
            runpy.run_module("folgo", run_name="__main__")
        self.assertEqual(self.cuenta("origen"), 3)
        self.assertTrue(acceso.clave_bien(CLAVE))
        self.assertEqual(len(list((config.DATOS / "copias").glob("estropeada-*.db"))), 1, "lo roto se aparta, no se borra")

    def test_una_copia_no_lleva_sesiones(self):
        with contextlib.closing(sqlite3.connect(bd.copia())) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM sesion").fetchone()[0], 0)
        self.assertEqual(self.cuenta("sesion"), 1)

    def test_borrar_todo_se_lleva_lo_que_se_estaba_subiendo(self):
        i = subida.nueva("salud.zip", 10)["id"]
        subida.trozo(i, 0, b"PRIVADO")
        self.assertEqual(self.borrar("todo").status_code, 200)
        self.assertFalse((config.DATOS / "subida.tmp").exists())

    def test_borrar_se_lleva_las_copias(self):
        bd.copia_del_dia("2026-04-01")
        self.assertEqual(self.borrar("hevy").status_code, 200)
        self.assertEqual(bd.copias(), [])

    def test_un_nombre_no_se_vuelve_formula(self):
        self.assertEqual([privacidad._celda(v) for v in ("=HYPERLINK(1)", "@x", "Carrera", -3, None)],
                         ["'=HYPERLINK(1)", "'@x", "Carrera", -3, None])

    def test_borrar_pide_la_clave(self):
        self.assertEqual(self.borrar("todo", "otra-cosa").status_code, 403)
        self.assertEqual(self.borrar("sesion").status_code, 400)
        self.assertEqual(self.cuenta("origen"), 3)

    def test_borrar_una_fuente_deja_las_demas(self):
        bd.guardar("manda", "strava")
        self.assertEqual(self.borrar("strava").status_code, 200)
        self.assertEqual([self.cuenta(t) for t in ("origen", "detalle", "correccion", "fuerza", "bienestar")], [2, 0, 0, 1, 1])
        self.assertEqual(len(self.c.get("/api/datos").json()["acts"]), 2, "la fuente que mandaba ya no esconde al resto")

    def test_borrar_todo_no_deja_rastro_y_no_te_echa(self):
        bd.guardar("claves", {"hevy": {"clave": "SECRETO-H"}})
        bd.copia()
        self.assertEqual(self.borrar("todo").status_code, 200)
        self.assertEqual([self.cuenta(t) for t in (*privacidad.TABLAS.values(),)], [0] * 6)
        self.assertIsNone(bd.leer("claves"))
        self.assertFalse((config.DATOS / "copia.db").exists())
        for p in config.DATOS.glob("folgo.db*"):
            self.assertFalse(b"Rodaje" in p.read_bytes() or b"SECRETO" in p.read_bytes(), p.name)
        self.assertEqual(self.c.get("/api/datos").json()["acts"], [])
        self.assertTrue(acceso.clave_bien(CLAVE))

    def test_no_se_borra_lo_que_volveria_solo(self):
        with mock.patch.object(conexiones, "DEL_SERVIDOR", {"strava"}):
            for que in ("strava", "todo"):
                r = self.borrar(que)
                self.assertEqual(r.status_code, 400)
                self.assertIn(".env", r.json()["error"])
        bd.guardar("claves", {"intervals": {"clave": "x"}})
        self.assertIn("Desconecta", self.borrar("bienestar").json()["error"])
        self.assertEqual((self.cuenta("origen"), self.cuenta("bienestar")), (3, 1))

    def test_no_se_borra_a_media_sincronizacion(self):
        with mock.patch.object(sincro, "_turno") as t:
            t.acquire.return_value = False
            self.assertEqual(self.borrar("strava").status_code, 409)
        self.assertEqual(self.cuenta("origen"), 3)

    def test_desconectar_strava_quita_el_permiso_alli(self):
        def poner():
            bd.guardar("claves", {"strava": {"id": "12", "secreto": "a" * 40}})
            bd.guardar("strava_refresco", "r-1")
            conexiones.aplicar()
        poner()
        with mock.patch.object(strava, "pedir", return_value=(None, {})) as p:
            r = self.c.post("/api/conectar", json={"fuente": "strava", "valores": None}, headers=O)
        self.assertIsNone(r.json()["aviso"])
        self.assertEqual((p.call_args.args[0], p.call_args.kwargs["datos"]["token"]), ("https://www.strava.com/oauth/revoke", "r-1"))
        self.assertIsNone(bd.leer("strava_refresco"))
        poner()
        with mock.patch.object(strava, "pedir", side_effect=SinPermiso("401")):
            r = self.c.post("/api/conectar", json={"fuente": "strava", "valores": None}, headers=O)
        self.assertIn("strava.com/settings/apps", r.json()["aviso"])
        self.assertIsNone(bd.leer("strava_refresco"), "aunque Strava no conteste, aquí se olvida")

    def test_borrar_strava_olvida_el_estado_y_avisa(self):
        bd.guardar("claves", {"strava": {"id": "12", "secreto": "a" * 40}})
        bd.guardar("strava_refresco", "r-1")
        bd.guardar("estado", {"strava": {"bien": 1, "completa": 1}, "hevy": {"bien": 1}})
        conexiones.aplicar()
        with mock.patch.object(strava, "pedir", side_effect=SinPermiso("401")):
            r = self.borrar("strava")
        self.assertIn("strava.com/settings/apps", r.json()["aviso"])
        self.assertEqual(list(bd.leer("estado")), ["hevy"], "al reconectar tiene que bajarlo todo otra vez")

    def test_sin_clave_vale_haber_entrado_hace_poco(self):
        bd.guardar("clave", None)
        self.assertEqual(self.borrar("hevy", "").status_code, 200)
        with bd.abrir() as c:
            c.execute("UPDATE sesion SET creada=creada-3600")
        r = self.borrar("strava", "")
        self.assertEqual(r.status_code, 403)
        self.assertIn("GitHub", r.json()["error"])

    def test_las_ip_no_se_quedan(self):
        with bd.abrir() as c:
            c.execute("INSERT INTO intento VALUES(1,'clave:203.0.113.9')")
            c.execute("INSERT INTO sesion VALUES('vieja',1,1,2,'x','y')")
        acceso.limpiar()
        self.assertEqual((self.cuenta("intento"), self.cuenta("sesion")), (0, 1))


if __name__ == "__main__":
    unittest.main()
