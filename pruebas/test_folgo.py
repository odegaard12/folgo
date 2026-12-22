import json
import time
import unittest
from unittest import mock

from starlette.testclient import TestClient

from folgo import acceso, app, bd, config, unir
from folgo.fuentes import intervals, strava

bd.preparar()
_real = acceso._scrypt
acceso._scrypt = lambda c, s: __import__('hashlib').scrypt(c.encode(), salt=s, n=16, r=8, p=1, dklen=32)  # rápido, solo aquí
CLAVE = "una-clave-de-prueba"


def f(fuente, i, inicio, dep="Run", seg=3600, km=10.0, **k):
    return {"fuente": fuente, "id": i, "inicio": "2026-05-01T" + inicio, "deporte": dep, "nombre": k.pop("nombre", None),
            "seg": seg, "total": seg, "km": km, "desnivel": None, "kcal": None, "pulso": None, "pulso_max": None,
            "carga": None, "traza": None, "aparato": None, **k}


class Unir(unittest.TestCase):
    def n(self, *filas):
        return len(unir.agrupar(filas))

    def test_misma_actividad(self):
        self.assertEqual(self.n(f("strava", "1", "10:00:00"), f("intervals", "2", "10:01:30")), 1)
        self.assertEqual(self.n(f("strava", "1", "10:00:00", "Padel", km=None), f("intervals", "2", "10:20:00", "Workout", km=None)), 1)
        self.assertEqual(self.n(f("strava", "1", "10:00:00"), f("strava", "2", "10:00:40", km=10.3)), 1, "dos relojes")
        self.assertEqual(self.n(f("strava", "1", "12:00:00"), f("intervals", "2", "10:00:05", km=10.1)), 1, "hora en UTC")

    def test_actividades_distintas(self):
        self.assertEqual(self.n(f("strava", "1", "10:00:00", seg=600, km=2), f("strava", "2", "10:11:00")), 2, "calentar y correr")
        self.assertEqual(self.n(f("strava", "1", "10:00:00"), f("intervals", "2", "11:00:00", seg=1800, km=5)), 2, "seguidas")
        self.assertEqual(self.n(f("strava", "1", "10:00:00"), f("intervals", "2", "10:30:00", "WeightTraining", km=None)), 2)

    def test_empareja_con_la_mas_cercana(self):
        g = unir.agrupar([f("strava", "a", "18:20:00", seg=500, km=1), f("strava", "b", "18:29:00"),
                          f("intervals", "x", "18:28:50"), f("intervals", "y", "18:20:05", seg=500, km=1)])
        self.assertEqual(sorted(sorted(x["id"] for x in y) for y in g), [["a", "y"], ["b", "x"]])

    def test_fundir(self):
        a = unir.fundir([f("intervals", "2", "10:00:00", km=13.0, pulso=150, carga=80), f("strava", "1", "10:00:00", km=10.0, nombre="Rodaje")])
        self.assertEqual((a["id"], a["km"], a["pulso"], a["carga"], a["dudas"]), ("strava-1", 10.0, 150, 80, ["km"]))
        self.assertIsNone(unir.fundir([f("strava", "1", "10:00:00", "Padel", km=4.2)])["km"])
        c = {("strava", "1"): {"km": 9.5, "deporte": "TrailRun"}}
        self.assertEqual(unir.fundir([f("strava", "1", "10:00:00")], None, c)["km"], 9.5)
        self.assertIsNone(unir.fundir([f("strava", "1", "10:00:00")], None, {("strava", "1"): {"oculta": True}}))

    def test_hora_desfasada_con_pausas(self):
        self.assertEqual(self.n(f("strava", "1", "18:56:35", "Ride", seg=4781, km=12.78), f("archivo", "2", "19:56:35", "Ride", seg=1500, km=12.68)), 1)

    def test_un_trozo_no_aporta_cifras(self):
        larga = f("strava", "1", "08:39:00", "Ride", seg=18000, km=None)
        trozo = f("intervals", "2", "12:00:00", "Ride", seg=260, km=.9)
        otra = f("archivo", "3", "08:39:20", "Ride", seg=18100, km=75.8)
        g, = unir.agrupar([larga, trozo, otra])
        a = unir.fundir(g)
        self.assertEqual((a["km"], a["dudas"], len(a["origenes"])), (75.8, [], 3))

    def test_desnivel_imposible(self):
        self.assertIsNone(unir.fundir([{**f("strava", "1", "10:00:00", km=5.1), "desnivel": 3474}])["desnivel"])
        self.assertEqual(unir.fundir([{**f("strava", "1", "10:00:00", km=5.1), "desnivel": 400}])["desnivel"], 400)

    def test_fuente_que_manda(self):
        with bd.abrir() as c:
            c.execute("DELETE FROM origen")
        bd.guardar_origen([f("strava", "1", "10:00:00"), f("intervals", "2", "10:00:20"), f("intervals", "3", "20:00:00", seg=300, km=.4)])
        for manda, n, fuera in ((None, 2, 0), ("strava", 1, 1)):
            bd.guardar("manda", manda)
            self.assertEqual(unir.recalcular(), (3, n))
            self.assertEqual(len(bd.leer("sueltas")), fuera)
        bd.guardar("manda", None)

    def test_regla(self):
        r = [{"si": "padel", "de": ["Workout"], "a": "Padel"}]
        self.assertEqual(unir.fundir([f("strava", "1", "10:00:00", "Workout", nombre="Pádel martes")], r)["deporte"], "Padel")


class Fuentes(unittest.TestCase):
    def test_intervals_descarta_lo_vacio_de_strava(self):
        acts = [{"id": 1, "source": "STRAVA", "start_date_local": "2026-05-01T10:00:00", "_note": "no disponible"},
                {"id": "i2", "type": "Run", "source": "GARMIN_CONNECT", "start_date_local": "2026-05-01T10:00:00", "moving_time": 60}]
        with mock.patch.object(intervals, "_get", side_effect=[acts, []]):
            self.assertEqual(intervals.sincronizar(), 1)

    def test_strava_conserva_las_calorias_del_detalle(self):
        a = {"id": 7, "start_date_local": "2025-01-01T10:00:00Z", "sport_type": "Run", "moving_time": 60, "distance": 200}
        bd.guardar_origen([strava.fila({**a, "calories": 321})])
        bd.guardar_origen([strava.fila(a)])
        with bd.abrir() as c:
            self.assertEqual(c.execute("SELECT kcal FROM origen WHERE id='7'").fetchone()[0], 321)


class Acceso(unittest.TestCase):
    O = {"origin": "http://localhost:8080"}

    def setUp(self):
        bd.preparar()
        with bd.abrir() as c:
            c.execute("DELETE FROM intento")
        bd.guardar("totp", None)
        acceso.poner_clave(CLAVE)
        self.c = TestClient(app.crear(), base_url="http://localhost:8080", follow_redirects=False)

    def entrar(self, clave=CLAVE, **k):
        return self.c.post("/acceso", json={"clave": clave, **k}, headers=self.O)

    def test_sin_sesion_no_se_ve_nada(self):
        abiertas = set()
        for r in self.c.app.routes:
            ruta = r.path.replace("{id}", "strava-1")
            for m in r.methods - {"HEAD"}:
                cab = {**self.O, "content-type": "application/octet-stream"} if ruta.endswith("/trozo") else self.O
                s = self.c.request(m, ruta, headers=cab, json={} if m == "POST" else None)
                if s.status_code not in (401,) and not (ruta == "/" and s.status_code == 303):
                    abiertas.add(ruta)
        self.assertEqual(abiertas - app.PUBLICO, set())

    def test_entrar_y_salir(self):
        r = self.entrar()
        self.assertEqual(r.status_code, 200)
        g = r.headers["set-cookie"].lower()
        self.assertTrue("httponly" in g and "samesite=lax" in g)
        self.assertEqual(self.c.get("/api/datos").status_code, 200)
        vieja = dict(self.c.cookies)
        self.c.post("/salir", json={}, headers=self.O)
        self.c.cookies.update(vieja)
        self.assertEqual(self.c.get("/api/datos").status_code, 401, "la sesión cerrada no revive")

    def test_salud_por_ip_y_nada_mas(self):
        h = {"host": "10.0.0.5:8091"}
        r = self.c.get("/salud", headers=h)
        self.assertEqual((r.status_code, r.text), (200, "bien"))
        for ruta in ("/", "/acceso", "/api/datos", "/salud/", "/salud/../api/datos"):
            self.assertEqual(self.c.get(ruta, headers=h).status_code, 400, ruta)
        self.assertEqual(self.c.post("/salud", headers={**h, **self.O}).status_code, 400)

    def test_otro_origen(self):
        self.entrar()
        for h in ({}, {"origin": "https://malo.example"}, {"origin": "null"}):
            self.assertEqual(self.c.post("/api/ajustes", json={}, headers=h).status_code, 403)
        self.assertEqual(self.c.post("/api/ajustes", content="{}", headers={**self.O, "content-type": "text/plain"}).status_code, 403)
        self.assertEqual(self.c.get("/acceso", headers={"host": "malo.example"}).status_code, 400)

    def test_limite_de_intentos(self):
        self.assertEqual([self.entrar("mala-mala-mala").status_code for _ in range(6)], [401] * 5 + [429])
        self.assertEqual(self.entrar().status_code, 429, "ni con la buena mientras dura el bloqueo")

    def test_un_ataque_no_cierra_las_otras_vias(self):
        for i in range(60):
            acceso.anotar_intento(f"ip{i}")
        self.assertFalse(acceso.anotar_intento("dueño"))
        self.assertTrue(acceso.anotar_intento("dueño", "github"))
        self.assertTrue(acceso.anotar_intento("dueño", "dentro"))

    def test_una_vuelta_ajena_de_github_no_gasta_intentos(self):
        with mock.patch.object(acceso, "hay_github", return_value=True):
            for _ in range(8):
                self.c.get("/acceso/github/vuelta?code=x&state=y", follow_redirects=False)
        with bd.abrir() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM intento").fetchone()[0], 0)

    def test_segundo_factor(self):
        self.assertEqual(acceso.totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59 // 30), "287082")  # vector del RFC 6238
        s, _ = acceso.nuevo_totp()
        paso = int(time.time()) // 30
        self.assertTrue(acceso.activar_totp(acceso.totp(s, paso - 1)))
        self.assertEqual(self.entrar().status_code, 401)
        c = acceso.totp(s, paso)
        self.assertEqual(self.entrar(codigo=c).status_code, 200)
        self.assertEqual(self.entrar(codigo=c).status_code, 401, "un código no vale dos veces")

    def test_github(self):
        for quien, bien in ((42, True), (43, False)):
            r = self.c.get("/acceso/github")
            estado = r.headers["location"].split("state=")[1].split("&")[0]
            with mock.patch.object(acceso, "pedir", side_effect=[({"access_token": "t"}, {}), ({"id": quien}, {})]):
                r = self.c.get(f"/acceso/github/vuelta?code=c&state={estado}")
            self.assertEqual(r.headers["location"] == "/", bien)
        self.c.get("/acceso/github")
        self.assertIn("error", self.c.get("/acceso/github/vuelta?code=c&state=otro").headers["location"])

    def test_cambiar_la_clave_echa_a_todos(self):
        self.entrar()
        acceso.poner_clave("otra-clave-distinta")
        self.assertEqual(self.c.get("/api/datos").status_code, 401)

    def test_correccion(self):
        bd.guardar_origen([f("strava", "900", "04:00:00")])
        unir.recalcular()
        self.entrar()
        manda = lambda c: self.c.post("/api/correccion", json={"fuente": "strava", "id": "900", "cambios": c}, headers=self.O).status_code
        self.assertEqual(manda({"km": -1}), 400)
        self.assertEqual(manda({"traza": "x"}), 400)
        self.assertEqual(manda({"oculta": True}), 200)
        ids = lambda: [a["id"] for a in self.c.get("/api/datos").json()["acts"]]
        self.assertNotIn("strava-900", ids())
        self.assertEqual(manda({"oculta": None}), 200)
        self.assertIn("strava-900", ids())

    def test_lo_que_sale_no_lleva_secretos(self):
        bd.guardar("strava_refresco", "SECRETO-R")
        self.entrar()
        t = json.dumps(self.c.get("/api/datos").json()) + json.dumps(self.c.get("/api/seguridad").json())
        self.assertNotIn("SECRETO", t)
        self.assertNotIn(acceso._huella(self.c.cookies[acceso.COOKIE]), t)
        self.assertFalse(config.SEGURO)


if __name__ == "__main__":
    unittest.main()


class Novedades11(unittest.TestCase):
    def setUp(self):
        with bd.abrir() as c:
            for t in ("origen", "detalle", "fuerza", "actividad", "correccion", "ajuste"):
                c.execute(f"DELETE FROM {t}")

    def test_hevy_guarda_lo_que_va_sin_peso_y_lo_que_se_borra(self):
        from folgo.fuentes import hevy
        s = lambda **k: {"type": "normal", **k}
        dos = [{"id": "h1", "start_time": "2026-05-01T09:00:00Z", "exercises": [
            {"title": "Curl", "sets": [s(weight_kg=35, reps=10), s(weight_kg=35, reps=8)]},
            {"title": "Plancha", "sets": [s(duration_seconds=40), s(duration_seconds=60)]},
            {"title": "Vacío", "sets": [s()]}]}]
        bd.guardar_origen([f("strava", "1", "11:00:00", "WeightTraining", km=None)])
        with mock.patch.object(hevy, "pedir", lambda *a, **k: ({"workouts": dos, "page_count": 1}, {})):
            hevy.sincronizar()
            unir.recalcular()
            from folgo import datos
            self.assertEqual(datos.detalle("strava-1")["ejercicios"],
                             [["Curl", [[35, 10, 0], [35, 8, 0]]], ["Plancha", [[0, 0, 40], [0, 0, 60]]]])
            del dos[0]["exercises"][0]
            hevy.sincronizar()
        with bd.abrir() as c:
            self.assertEqual([tuple(r) for r in c.execute("SELECT ejercicio,seg FROM fuerza")], [("Plancha", 60)])

    def test_zonas_y_rutas_repetidas(self):
        from folgo import datos
        from folgo.fuentes.archivos import codificar
        ida = [(40 + i / 1000, -3 + (i % 3) / 2000) for i in range(40)]
        otra = [(40 + (i % 3) / 2000, -3 + i / 1000) for i in range(40)]
        cerca = [(a + .0002, b) for a, b in ida]
        bd.guardar_origen([f("strava", "1", "08:00:00", traza=codificar(ida), pulso=150, pulso_max=200),
                           f("strava", "2", "12:00:00", traza=codificar(cerca[::-1])),
                           f("strava", "3", "16:00:00", traza=codificar(otra))])
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,series) VALUES('strava','1',?)",
                      (json.dumps({"time": [0, 60, 120, 1000, 1010], "heartrate": [100, 100, 170, 170, 190]}),))
        unir.recalcular()
        a = next(x for x in datos.todo()["acts"] if x["id"] == "strava-1")
        self.assertEqual(a["z"], [60, 0, 0, 60, 10], "la pausa de 880 s no cuenta")
        self.assertEqual([v[0] for v in datos.detalle("strava-1")["veces"]], ["strava-1", "strava-2"], "ida y vuelta, no la otra")

    def test_strava_pide_solo_las_series_que_faltan(self):
        bd.guardar_origen([f("strava", "1", "08:00:00", pulso=150), f("strava", "2", "12:00:00", pulso=150), f("strava", "3", "16:00:00")])
        unir.recalcular()
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,series) VALUES('strava','1','{}')")
        with mock.patch.object(strava, "_get", return_value=({"time": {"data": [0, 5]}, "heartrate": {"data": [90, 91]}}, False)) as g:
            strava._series_que_faltan("x")
            strava._series_que_faltan("x")
        self.assertEqual([k.args[1] for k in g.call_args_list], ["/activities/2/streams"])

    def test_una_base_de_la_1_0_se_actualiza_sin_perder_nada(self):
        import sqlite3, tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, mock.patch.object(config, "DATOS", Path(d)):
            c = sqlite3.connect(Path(d) / "folgo.db")
            c.executescript("CREATE TABLE detalle(fuente TEXT,id TEXT,resumen TEXT,series TEXT,PRIMARY KEY(fuente,id));"
                            "CREATE TABLE fuerza(sesion TEXT,dia TEXT,ejercicio TEXT,peso REAL,reps INTEGER,volumen REAL,PRIMARY KEY(sesion,ejercicio));"
                            "INSERT INTO fuerza VALUES('a','2026-01-01','Curl',10,8,80);")
            c.close()
            bd.preparar()
            bd.preparar()
            with bd.abrir() as c:
                self.assertEqual(tuple(c.execute("SELECT ejercicio,peso,series FROM fuerza").fetchone()), ("Curl", 10, None))


class PrimerArranque(unittest.TestCase):
    O = {"origin": "http://localhost:8080"}

    def setUp(self):
        with bd.abrir() as c:
            for t in ("intento", "sesion", "ajuste"):
                c.execute(f"DELETE FROM {t}")
        self.gh = mock.patch.object(config, "GITHUB_ID", "")
        self.gh.start()
        self.addCleanup(self.gh.stop)
        self.c = TestClient(app.crear(), base_url="http://localhost:8080", follow_redirects=False)

    def poner(self, codigo, clave=CLAVE):
        return self.c.post("/acceso/primera", json={"codigo": codigo, "clave": clave}, headers=self.O).status_code

    def test_solo_quien_ve_la_consola_pone_la_primera_clave(self):
        cod = acceso.codigo_inicial()
        self.assertTrue(self.c.get("/acceso/opciones").json()["estrenar"])
        self.assertNotIn(cod, self.c.get("/acceso/opciones").text)
        self.assertEqual(self.poner("AAAA-AAAA-AAAA"), 403)
        self.assertEqual(self.poner(""), 403)
        self.assertEqual(self.poner(cod, "corta"), 400)
        self.assertEqual(self.poner(cod.lower().replace("-", " ")), 200)
        self.assertEqual(self.c.get("/api/datos").status_code, 200, "entra directamente")
        self.assertEqual(self.poner(cod, "otra-clave-distinta"), 403, "no vale dos veces")
        self.assertTrue(acceso.clave_bien(CLAVE))

    def test_con_clave_puesta_el_codigo_no_sirve(self):
        cod = acceso.codigo_inicial()
        acceso.poner_clave(CLAVE)
        self.assertEqual(self.poner(cod, "otra-clave-distinta"), 403)
        self.assertTrue(acceso.clave_bien(CLAVE))

    def test_el_codigo_no_se_adivina_a_fuerza_de_probar(self):
        acceso.codigo_inicial()
        self.assertEqual([self.poner("X" * 12) for _ in range(6)][-1], 429)

    def test_conectar_una_fuente_desde_la_web(self):
        from folgo import conexiones
        from folgo.fuentes import SinPermiso
        self.addCleanup(conexiones.aplicar)
        self.addCleanup(bd.guardar, "claves", None)
        poner = lambda f, v: self.c.post("/api/conectar", json={"fuente": f, "valores": v}, headers=self.O)
        self.assertEqual(poner("intervals", {"clave": "abc"}).status_code, 401)
        self.assertEqual(self.poner(acceso.codigo_inicial()), 200)
        with mock.patch.object(intervals, "pedir", side_effect=SinPermiso("401")):
            self.assertIn("no vale", poner("intervals", {"clave": "clave-secreta-1"}).json()["error"])
        self.assertEqual(config.INTERVALS_CLAVE, "")
        with mock.patch.object(intervals, "pedir", return_value=({}, {})):
            self.assertEqual(poner("intervals", {"clave": " clave-secreta-1 "}).status_code, 200)
        self.assertEqual(config.INTERVALS_CLAVE, "clave-secreta-1")
        self.assertEqual(poner("strava", {"id": "12", "secreto": "corto"}).status_code, 400)
        self.assertEqual(poner("strava", {"id": "12", "secreto": "a" * 40}).status_code, 200)
        self.assertEqual(poner("otra", {"clave": "x"}).status_code, 400)
        t = self.c.get("/api/datos")
        self.assertEqual(t.json()["conexiones"], {"strava": "web", "intervals": "web", "hevy": None})
        self.assertNotIn("clave-secreta-1", t.text)
        self.assertNotIn("a" * 40, t.text)
        self.assertEqual(poner("intervals", None).status_code, 200)
        self.assertEqual(config.INTERVALS_CLAVE, "")

    def test_lo_del_env_manda(self):
        from folgo import conexiones
        with mock.patch.object(conexiones, "DEL_SERVIDOR", {"hevy"}), mock.patch.object(config, "HEVY_CLAVE", "del-env"):
            with self.assertRaises(conexiones.NoVale):
                conexiones.guardar("hevy", {"clave": "otra"})
            conexiones.aplicar()
            self.assertEqual(config.HEVY_CLAVE, "del-env")

    def test_la_copia_se_puede_abrir(self):
        bd.guardar("prueba", {"a": 1})
        bd.copia()
        import sqlite3
        d = bd.copia()
        c = sqlite3.connect(d)
        self.assertEqual(c.execute("SELECT valor FROM ajuste WHERE clave='prueba'").fetchone()[0], '{"a": 1}')
        c.close()
        bd.guardar("prueba", None)
        d.unlink()
