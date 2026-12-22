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
