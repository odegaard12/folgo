import json
import time
import unittest
from datetime import date, timedelta
from unittest import mock

from starlette.testclient import TestClient

from folgo import acceso, app, bd, cambios, config, datos, unir
from folgo.rutas import codificar
from folgo.fuentes import SinPermiso, hevy, intervals, strava

bd.preparar()
_real = acceso._scrypt
acceso._scrypt = lambda c, s: __import__('hashlib').scrypt(c.encode(), salt=s, n=16, r=8, p=1, dklen=32)  # rápido, solo aquí
CLAVE = "una-clave-de-prueba"


def f(fuente, i, inicio, dep="Run", seg=3600, km=10.0, **k):
    return {"fuente": fuente, "id": i, "inicio": "2026-05-01T" + inicio, "deporte": dep, "nombre": k.pop("nombre", None),
            "seg": seg, "total": seg, "km": km, "desnivel": None, "kcal": None, "pulso": None, "pulso_max": None,
            "carga": None, "traza": None, "aparato": None, **k}


class Cita(unittest.TestCase):
    BIEN = {"nombre": " Media ", "fecha": "2027-02-14", "km": 21.1, "f": "correr"}

    def test_se_guarda_limpia_y_se_quita(self):
        cambios.ajustar({"cita": {**self.BIEN, "sobra": 1}})
        self.assertEqual(datos.todo()["cita"], {**self.BIEN, "nombre": "Media"})
        cambios.ajustar({"cita": None})
        self.assertIsNone(datos.todo()["cita"])

    def test_no_entra_nada_raro(self):
        for mal in ({"nombre": " "}, {"nombre": "x" * 81}, {"nombre": 3}, {"fecha": "ayer"}, {"fecha": None}, {"km": -1}, {"km": True},
                    {"km": float("nan")}, {"km": "21"}, {"f": "<b>"}, {"f": ["correr"]}):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"cita": {**self.BIEN, **mal}})
        for mal in ("hola", [1], 5):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"cita": mal})


class Plan(unittest.TestCase):
    SES = {"d": "2027-01-12", "f": "bici", "n": "Umbral", "m": 60, "x": "", "p": [[600, 50, 70, 85, "Calienta"]]}

    def poner(self, **k):
        cambios.ajustar({"plan": {"n": "Mi plan", "s": [self.SES], **k}})

    def test_se_guarda_en_orden_y_se_quita(self):
        self.poner(s=[self.SES, {**self.SES, "d": "2027-01-05", "sobra": 1}], sobra=1)
        p = datos.todo()["plan"]
        self.assertEqual([s["d"] for s in p["s"]], ["2027-01-05", "2027-01-12"])
        self.assertNotIn("sobra", json.dumps(p))
        cambios.ajustar({"plan": None})
        self.assertIsNone(datos.todo()["plan"])

    def test_no_entra_nada_raro(self):
        for mal in ({"d": "ayer"}, {"f": "<b>"}, {"n": ""}, {"m": 0}, {"m": True}, {"m": float("nan")}, {"x": 3}, {"si": 3}, {"p": [[1, 2]]}, {"p": [[60, 50, 900, 0, ""]]}, {"p": 7}):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                self.poner(s=[{**self.SES, **mal}])
        for mal in ({"s": []}, {"s": 5}, {"s": [self.SES] * 501}, {"b": [{"d": "x", "n": "a"}]}, {"r": [1]}, {"n": None}):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                self.poner(**mal)
        for mal in ("hola", [1], 5):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"plan": mal})


class Sesion(unittest.TestCase):
    def setUp(self):
        cambios.ajustar({"plan": {"n": "Mi plan", "s": [{"d": "2027-01-12", "f": "bici", "n": "Uno", "m": 60}, {"d": "2027-01-14", "f": "bici", "n": "Dos", "m": 60}]}})
        self.addCleanup(cambios.ajustar, {"plan": None})

    def cambiar(self, **k):
        cambios.ajustar({"sesion": {"i": 0, "d": "2027-01-12", "n": "Uno", **k}})
        return datos.todo()["plan"]["s"]

    def test_se_mueve_se_salta_y_vuelve(self):
        self.assertEqual(self.cambiar(e="no")[0]["e"], "no")
        self.assertNotIn("e", self.cambiar(e=None)[0])
        self.assertEqual([s["n"] for s in self.cambiar(a="2027-01-15")], ["Dos", "Uno"])

    def test_se_edita_se_anade_y_se_quita(self):
        s = self.cambiar(a="2027-01-13", pon={"f": "correr", "n": "Trote", "m": 30, "x": "Suave"})[0]
        self.assertEqual((s["d"], s["f"], s["n"], s["m"], s["x"]), ("2027-01-13", "correr", "Trote", 30, "Suave"))
        cambios.ajustar({"sesion": {"nueva": {"d": "2027-01-10", "f": "suave", "n": "Pilates", "m": 55}}})
        self.assertEqual([x["n"] for x in datos.todo()["plan"]["s"]], ["Pilates", "Trote", "Dos"])
        for mal in ({"nueva": {"d": "ayer"}}, {"nueva": 3}, {"i": 0, "d": "2027-01-10", "n": "Pilates", "pon": {"f": "x"}}, {"i": 0, "d": "2027-01-10", "n": "Pilates", "pon": 3}):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"sesion": mal})
        for d, n in (("2027-01-10", "Pilates"), ("2027-01-13", "Trote"), ("2027-01-14", "Dos")):
            cambios.ajustar({"sesion": {"i": 0, "d": d, "n": n, "quita": True}})
        self.assertIsNone(datos.todo()["plan"], "sin sesiones no hay plan")
        cambios.ajustar({"sesion": {"nueva": {"d": "2027-01-10", "f": "suave", "n": "Pilates", "m": 55}}})
        self.assertEqual(datos.todo()["plan"]["n"], "Mi plan")

    def test_las_semanas_guardadas_se_limpian_y_van_en_la_copia(self):
        s = {"d": "2027-01-11", "f": "bici", "n": "Uno", "m": 60, "x": "", "p": [[3600, 60, 60, 0, ""]]}
        cambios.ajustar({"semanas": [{"n": " Carga ", "s": [{**s, "e": "si", "otro": 1}], "r": []}]})
        self.assertEqual(datos.todo()["semanas"], [{"n": "Carga", "s": [s]}])
        for mal in (None, {}, [3], [{"n": "", "s": [s]}], [{"n": "V", "s": []}], [{"n": "A", "s": [s]}] * 41, [{"n": "A", "s": [s] * 61}]):
            with self.subTest(str(mal)[:40]), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"semanas": mal})
        cambios.ajustar({"semanas": []})
        self.assertEqual(datos.todo()["semanas"], [])

    def test_los_tramos_se_quedan_solo_si_sigue_siendo_la_misma(self):
        cambios.ajustar({"plan": {"n": "P", "s": [{"d": "2027-01-12", "f": "bici", "n": "Uno", "m": 60, "p": [[3600, 60, 60, 0, ""]]}]}})
        self.assertIn("p", self.cambiar(pon={"f": "bici", "n": "Uno", "m": 60, "x": "Otra nota"})[0])
        self.assertNotIn("p", self.cambiar(pon={"f": "bici", "n": "Uno", "m": 45, "x": ""})[0])

    def test_no_toca_otra_ni_guarda_nada_raro(self):
        for mal in ({"n": "Dos"}, {"i": 9}, {"i": -1}, {"i": True}, {"i": "0"}, {"a": "ayer"}, {"e": "<b>"}, {"e": 1}):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                self.cambiar(**mal)
        with self.assertRaises(cambios.Fallo):
            cambios.ajustar({"sesion": 3})
        self.assertEqual([s["n"] for s in datos.todo()["plan"]["s"]], ["Uno", "Dos"])


class CadaDia(unittest.TestCase):
    def test_se_tacha_se_cambia_y_se_quita(self):
        self.addCleanup(lambda: bd.guardar("habitos", None))
        for mal in ({"n": ""}, {"n": "Nadie", "dia": "2026-05-01", "v": True}, {"n": "Nadie", "x": 3}, 5, None):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"habito": mal})
        cambios.ajustar({"habito": {"n": " Estirar ", "x": "10 min"}})
        for v in (True, True):
            cambios.ajustar({"habito": {"n": "Estirar", "dia": "2026-05-01", "v": v}})
        cambios.ajustar({"habito": {"n": "Estirar", "x": "15 min"}})              # cambiar la nota no pierde lo tachado
        self.assertEqual(datos.todo()["habitos"], [{"n": "Estirar", "x": "15 min", "d": ["2026-05-01"]}])
        for mal in ({"n": "Estirar", "dia": "2199-01-01", "v": True}, {"n": "Estirar", "dia": "2026-05-01", "v": 1}, {"n": "Estirar", "dia": "x", "v": True}):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"habito": mal})
        cambios.ajustar({"habito": {"n": "Estirar", "dia": "2026-05-01", "v": False}})
        self.assertEqual(datos.todo()["habitos"][0]["d"], [])
        for i in range(9):
            cambios.ajustar({"habito": {"n": f"Otro {i}"}})
        with self.assertRaises(cambios.Fallo):
            cambios.ajustar({"habito": {"n": "Uno más"}})
        for q in datos.todo()["habitos"]:
            cambios.ajustar({"habito": {"n": q["n"], "quita": True}})
        self.assertEqual(datos.todo()["habitos"], [])


class Peso(unittest.TestCase):
    def test_se_apunta_se_cambia_y_se_quita(self):
        def dias():
            return {b["dia"]: b for b in datos.todo()["bienestar"]}
        def limpia():
            with bd.abrir() as c:
                c.execute("DELETE FROM bienestar WHERE dia IN ('2026-05-01','2026-05-02')")
        self.addCleanup(limpia)
        for mal in ({"dia": "2026-05-01"}, {"dia": "x", "v": 70}, {"dia": "2199-01-01", "v": 70}, {"dia": "2026-05-01", "v": True},
                    {"dia": "2026-05-01", "v": "70"}, {"dia": "2026-05-01", "v": 5}, {"dia": "2026-05-01", "v": float("nan")}, 5, None):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"peso": mal})
        for v in (70.04, 71):
            cambios.ajustar({"peso": {"dia": "2026-05-01", "v": v}})
        self.assertEqual(dias()["2026-05-01"]["peso"], 71)
        cambios.ajustar({"peso": {"dia": "2026-05-01", "v": None}})
        self.assertNotIn("2026-05-01", dias())                                     # no deja un día vacío
        bd.guardar_bienestar([{"dia": "2026-05-02", "pasos": 9000}])
        cambios.ajustar({"peso": {"dia": "2026-05-02", "v": 70}})
        cambios.ajustar({"peso": {"dia": "2026-05-02", "v": None}})
        self.assertEqual((dias()["2026-05-02"]["pasos"], dias()["2026-05-02"]["peso"]), (9000, None))


class Molestia(unittest.TestCase):
    def test_se_apunta_se_cambia_y_se_quita(self):
        self.addCleanup(cambios.ajustar, {"molestia": None})
        with self.assertRaises(cambios.Fallo):
            cambios.ajustar({"molestia": {"dia": "2026-05-01", "v": 3}})     # antes hay que decir qué
        cambios.ajustar({"molestia": {"n": " Rodilla "}})
        cambios.ajustar({"molestia": {"dia": "2026-05-01", "v": 0}})
        self.assertEqual(datos.todo()["molestia"], {"n": "Rodilla", "d": {"2026-05-01": 0}})
        for mal in ({"n": ""}, {"dia": "2026-05-01"}, {"dia": "2026-05-01", "v": 11}, {"dia": "2026-05-01", "v": True}, {"dia": "2199-01-01", "v": 1}, {"dia": "x", "v": 1}, 5):
            with self.subTest(mal), self.assertRaises(cambios.Fallo):
                cambios.ajustar({"molestia": mal})
        cambios.ajustar({"molestia": {"dia": "2026-05-01", "v": None}})
        self.assertEqual(datos.todo()["molestia"]["d"], {})


class Rodillo(unittest.TestCase):
    """El calendario de intervals.icu, de mentira."""
    def setUp(self):
        self.alli, self.pedido = {77: {"name": "De otro sitio"}}, []
        self.dia = (date.today() + timedelta(days=9)).isoformat()
        for q in (mock.patch.object(config, "INTERVALS_CLAVE", "x"), mock.patch.object(intervals, "pedir", self.pedir)):
            q.start()
            self.addCleanup(q.stop)
        self.addCleanup(cambios.ajustar, {"plan": None})
        self.addCleanup(bd.guardar, "rodillo", None)
        self.addCleanup(bd.guardar, "ftp", None)
        bd.guardar("ftp", None)
        self.ftp = {"types": ["Ride"], "ftp": 210}
        bici = {"f": "bici", "m": 60, "p": [[600, 50, 70, 85, "Bloque 1 de 4"], [90, 95, 95, 0, ""]]}
        cambios.ajustar({"plan": {"n": "P", "s": [{**bici, "d": self.dia, "n": "Uno"}, {**bici, "d": self.dia, "n": "Dos"},
                                                  {**bici, "d": "2026-01-05", "n": "Pasada"}, {"d": self.dia, "f": "correr", "n": "Correr", "m": 30}]}})

    def pedir(self, url, p, cab, manda=None):
        if not manda:
            return {"sportSettings": [{"types": ["Run"], "ftp": 9}, self.ftp]}, None
        self.pedido.append(manda[0])
        if url.endswith("/sport-settings/Ride"):
            self.ftp.update(manda[1])
            return None, None
        if url.endswith("/bulk"):
            r = [{**e, "id": 100 + len(self.alli) + i} for i, e in enumerate(manda[1])]
            self.alli.update({e["id"]: e for e in r})
            return r, None
        for e in manda[1]:
            self.alli.pop(e["id"], None)
        return None, None

    def nombres(self):
        return sorted(e["name"] for e in self.alli.values())

    def test_solo_la_bici_que_falta_y_en_escalones(self):
        self.assertEqual(cambios.rodillo({}), {"nuevas": 2, "quitadas": 0})
        self.assertEqual(self.nombres(), ["De otro sitio", "Dos", "Uno"])
        filas = next(e for e in self.alli.values() if e["name"] == "Uno")["description"].split("\n")
        self.assertEqual((len(filas), filas[0], filas[-1]), (7, "- 1m40s 52% 85rpm", "- 1m30s 95%"))
        self.assertEqual({k: datos.todo()["rodillo"][k] for k in ("cambios", "ftp")}, {"cambios": 0, "ftp": 210})
        self.assertEqual(cambios.rodillo({}), {"nuevas": 0, "quitadas": 0}, "enviar dos veces no duplica")

    def test_mover_saltar_y_quitar(self):
        cambios.rodillo({})
        i = next(k for k, s in enumerate(datos.todo()["plan"]["s"]) if s["n"] == "Uno")
        cambios.ajustar({"sesion": {"i": i, "d": self.dia, "n": "Uno", "e": "no"}})
        self.assertEqual(datos.todo()["rodillo"]["cambios"], 1)
        self.assertEqual(cambios.rodillo({}), {"nuevas": 0, "quitadas": 1})
        self.assertEqual(self.nombres(), ["De otro sitio", "Dos"])
        cambios.rodillo({"quitar": True})
        self.assertEqual(self.nombres(), ["De otro sitio"], "lo que no es de Folgo no se toca")
        self.assertIsNone(datos.todo()["rodillo"])

    def test_si_falla_al_quitar_se_termina_despues(self):
        cambios.rodillo({})
        s = datos.todo()["plan"]["s"]
        i = next(k for k, x in enumerate(s) if x["n"] == "Uno")
        otro = (date.today() + timedelta(days=11)).isoformat()
        cambios.ajustar({"sesion": {"i": i, "d": self.dia, "n": "Uno", "a": otro}})
        with mock.patch.object(intervals, "borrar", side_effect=RuntimeError), self.assertRaises(cambios.Fallo):
            cambios.rodillo({})
        self.assertEqual(self.nombres().count("Uno"), 2)
        self.assertEqual(cambios.rodillo({}), {"nuevas": 0, "quitadas": 1})
        self.assertEqual([e["start_date_local"][:10] for e in self.alli.values() if e["name"] == "Uno"], [otro])

    def test_el_ftp_va_a_los_dos_sitios(self):
        cambios.rodillo({})
        self.assertEqual(datos.todo()["ftp"], 210, "si no hay uno, se queda el de allí")
        cambios.ajustar({"ftp": 180})
        self.assertEqual((datos.todo()["ftp"], self.ftp["ftp"]), (180, 210), "guardar solo aquí no toca lo de allí")
        cambios.rodillo({"ftp": 185})
        self.assertEqual((datos.todo()["ftp"], datos.todo()["rodillo"]["ftp"], self.ftp["ftp"]), (185, 185, 185))
        self.ftp["indoor_ftp"] = 170
        cambios.rodillo({"ftp": 175})
        self.assertEqual((self.ftp["ftp"], self.ftp["indoor_ftp"]), (185, 175))
        for malo in (None, 20, 900, "200", 200.5, True):
            with self.subTest(malo), self.assertRaises(cambios.Fallo):
                cambios.rodillo({"ftp": malo})
        with mock.patch.object(intervals, "pedir", side_effect=RuntimeError), self.assertRaises(cambios.Fallo):
            cambios.rodillo({"ftp": 190})
        self.assertEqual(datos.todo()["ftp"], 175, "si allí falla, no se queda a medias")

    def test_el_ftp_recuerda_desde_cuando(self):
        bd.guardar("ftps", None)
        self.addCleanup(bd.guardar, "ftps", None)
        bd.guardar("ftp", 170)
        for w in (190, 182):
            cambios.ajustar({"ftp": w})
        hoy = date.today().isoformat()
        self.assertEqual(datos.todo()["ftps"], [["", 170], [hoy, 182]], "lo que había antes no tiene fecha, y de cada día queda el último")
        cambios.ajustar({"ftp": 170})
        self.assertEqual(datos.todo()["ftps"], [["", 170]], "si vuelve a estar como estaba, no ha cambiado")
        h = {"ftp": 200, "ftps": [["", 170], ["2026-03-10", 182], ["2026-06-01", 200]]}
        self.assertEqual([datos._ftp_de(h, d) for d in ("2025-01-01", "2026-03-10", "2026-03-11", "2026-12-01")], [170, 170, 182, 200])
        self.assertEqual(datos._ftp_de({"ftp": 150}, "2026-01-01"), 150)
        self.assertIsNone(datos._ftp_de({}, "2026-01-01"))

    def test_sin_clave_o_rechazada(self):
        with mock.patch.object(intervals, "pedir", side_effect=SinPermiso), self.assertRaises(cambios.Fallo):
            cambios.rodillo({})
        with mock.patch.object(config, "INTERVALS_CLAVE", ""), self.assertRaises(cambios.Fallo):
            cambios.rodillo({})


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

    def test_seguidos_no_es_a_la_vez(self):
        for fuente in ("archivo", "intervals"):
            self.assertEqual(self.n(f("strava", "1", "10:00:00", seg=480, km=1.5), f(fuente, "2", "10:09:00", seg=3000)), 2, fuente)

    def test_hecha_en_otro_huso(self):
        T = 1777600000
        self.assertEqual(self.n(f("strava", "1", "04:00:00", utc=T), f("archivo", "2", "11:00:20", km=10.1, utc=T + 20)), 1)
        ida, vuelta = f("strava", "1", "08:00:00", seg=1200, km=5, utc=T), f("archivo", "2", "17:00:40", seg=1215, km=5.05, utc=T + 32440)
        self.assertEqual(self.n(ida, vuelta), 2, "ir y volver del trabajo son dos")
        self.assertEqual(self.n(f("strava", "1", "04:00:00"), f("archivo", "2", "11:00:20")), 2, "sin la hora UTC no se adivina")

    def test_corregir_a_mano(self):
        S, I = ("strava", "1"), ("intervals", "i1")
        dep = lambda de, a: unir.fundir([f(*S, "10:00:00", de, desnivel=20)], None, {S: {"deporte": a}})
        self.assertEqual((dep("WeightTraining", "Run")["km"], dep("Run", "Padel")["km"]), (10.0, None))
        a = unir.fundir([f(*S, "10:00:00"), f(*I, "10:00:00")], None, {I: {"nombre": "Viejo", "km": 9}, S: {"nombre": "Nuevo"}})
        self.assertEqual((a["nombre"], a["km"]), ("Nuevo", 9), "gana la del registro principal")

    def test_hora_desfasada_con_pausas(self):
        self.assertEqual(self.n(f("strava", "1", "18:56:35", "Ride", seg=4781, km=12.78), f("archivo", "2", "19:56:35", "Ride", seg=1500, km=12.68)), 1)

    def test_el_reloj_que_siguio_grabando_solo_aporta_su_parte(self):
        mio = lambda **k: f("strava", "1", "10:00:00", "Padel", seg=5400, **k)
        reloj = lambda seg, **k: {**f("intervals", "2", "10:00:00", "Padel", seg=seg, kcal=1200, carga=60), **k}
        ver = lambda *g: [unir.fundir(list(g))[k] for k in ("kcal", "carga")]
        self.assertEqual(ver(mio(), reloj(10800)), [600, 30])
        self.assertEqual(ver(mio(), reloj(5700)), [1200, 60], "unos minutos no cambian nada")
        self.assertEqual(ver({**mio(), "total": 10800}, reloj(10800)), [1200, 60], "las paradas no son grabar de más")
        self.assertEqual(ver(mio(kcal=700), reloj(10800)), [700, 30], "lo que da Strava no se toca")

    def test_solo_se_pregunta_lo_que_no_esta_claro(self):
        g = [f("strava", "1", "10:00:00", km=10.0), f("intervals", "2", "10:00:00", seg=2400, km=13.0)]
        self.assertEqual(unir.fundir(g)["dudas"], ["seg", "km"])
        self.assertEqual(unir.fundir([g[0], {**g[1], "total": 3600}])["dudas"], ["km"], "solo cambian las paradas")
        self.assertEqual(unir.fundir(g, manda="strava")["dudas"], [], "ya se ha dicho cuál vale")
        self.assertEqual(unir.fundir(g, manda="intervals")["dudas"], ["seg", "km"], "la que manda no es la que se ve")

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


class LoQueCambiaFuera(unittest.TestCase):
    """Lo que se borra o se recorta en la fuente cambia aquí, y lo que falla un rato no borra nada."""

    def setUp(self):
        with bd.abrir() as c:
            for t in ("origen", "detalle", "actividad", "fuerza"):
                c.execute(f"DELETE FROM {t}")

    def ids(self, tabla="origen"):
        with bd.abrir() as c:
            return {r[0] for r in c.execute(f"SELECT id FROM {tabla}")}

    def strava(self, paginas, completa=True, detalle=None):
        def get(tok, ruta, **p):
            if ruta == "/athlete/activities":
                return (paginas[p["page"] - 1] if p["page"] <= len(paginas) else []), False
            raise detalle or RuntimeError("HTTP 404")
        with mock.patch.object(strava, "token", return_value="t"), mock.patch.object(strava, "_get", get):
            strava.sincronizar(completa)

    def una(self, i, seg=3600, m=10000):
        return {"id": i, "start_date_local": f"2026-05-{i:02d}T10:00:00Z", "sport_type": "Run", "moving_time": seg, "distance": m,
                "average_heartrate": 150}

    def test_una_pagina_corta_no_es_la_ultima(self):
        self.strava([[self.una(1)], [self.una(2)], [self.una(3)]])
        self.assertEqual(self.ids(), {"1", "2", "3"})

    def test_recortar_o_borrar_en_strava(self):
        self.strava([[self.una(1), self.una(2), self.una(3)]])
        with bd.abrir() as c:
            c.executemany("INSERT OR REPLACE INTO detalle(fuente,id,resumen,series) VALUES('strava',?,'{}','{}')", [("1",), ("2",), ("3",)])
        unir.recalcular()
        self.strava([[self.una(1), self.una(2, 1500, 5000)]], detalle=RuntimeError("HTTP 500"))
        self.assertEqual((self.ids(), self.ids("detalle")), ({"1", "2"}, {"1"}))

    def test_material(self):
        """El nombre se pide una vez, lo retirado no se repite y quitarlo en Strava lo quita aquí."""
        self.addCleanup(bd.guardar, "equipo", None)
        pedido, lista = [], [{**self.una(1), "gear_id": "g1"}, {**self.una(2), "gear_id": "b2"}, {**self.una(3), "gear_id": "g3"}]

        def get(tok, ruta, **p):
            if ruta == "/athlete/activities":
                return (lista if p["page"] == 1 else []), False
            if ruta.startswith("/gear/"):
                pedido.append(ruta[6:])
                if ruta.endswith("g3"):
                    raise RuntimeError("HTTP 404")
                return {"name": "Verdes" if ruta.endswith("g1") else None, "brand_name": "Marca", "model_name": "X", "distance": 512340,
                        "retired": ruta.endswith("b2")}, False
            raise RuntimeError("HTTP 500")
        with mock.patch.object(strava, "token", return_value="t"), mock.patch.object(strava, "_get", get):
            strava.sincronizar(True)
            self.assertEqual(sorted(pedido), ["b2", "g1", "g3"])
            self.assertEqual(bd.leer("equipo"), {"g1": ["Verdes", 512.3, False], "b2": ["Marca X", 512.3, True], "g3": ["", 0, True]})
            pedido.clear()
            strava.sincronizar(False)
            self.assertEqual(pedido, [], "cada ciclo no gasta consultas")
            lista[0]["gear_id"] = None
            unir.recalcular()
            self.assertEqual([a.get("g") for a in datos.todo()["acts"]], ["g1", "b2", "g3"])
            strava.sincronizar(True)
        self.assertEqual([a.get("g") for a in datos.todo()["acts"]], [None, "b2", "g3"])

    def test_con_dorsal(self):
        """Lo marcado en Strava vale, lo dicho a mano manda más, y el tiempo es el de meta."""
        with bd.abrir() as c:
            c.execute("DELETE FROM correccion")
        carrera = strava.fila({"id": 8, "start_date_local": "2025-01-10T10:00:00Z", "sport_type": "Run", "moving_time": 1500,
                               "elapsed_time": 1620, "distance": 5000, "workout_type": 1})
        bd.guardar_origen([{k: carrera.get(k) for k in bd.CAMPOS}, f("intervals", "9", "18:00:00")])
        unir.recalcular()
        tiempos = lambda: [a.get("b") for a in datos.todo()["acts"]]
        self.assertEqual(tiempos(), [1620, None])
        cambios.corregir({"fuente": "strava", "id": "8", "cambios": {"nota": "Mucho viento"}})
        cambios.ajustar({"dorsales": [["strava", "8", False], ["intervals", "9", True], ["strava", "no existe", True]]})
        a = datos.todo()["acts"]
        self.assertEqual((a[0].get("b"), a[0]["nd"], a[0]["w"][1], a[1]["b"]), (None, True, "Mucho viento", 3600))
        with bd.abrir() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM correccion").fetchone()[0], 2)
        for mal in ([], "x", [["strava", "8"]], [["strava", "8", 1]], [["strava", 8, True]]):
            with self.assertRaises(cambios.Fallo):
                cambios.ajustar({"dorsales": mal})
        bd.guardar_origen([{**{k: carrera.get(k) for k in bd.CAMPOS}, "prueba": 0}])
        with bd.abrir() as c:
            c.execute("DELETE FROM correccion")
        self.assertEqual(tiempos(), [None, None], "si se quita en Strava, se quita aquí")

    def test_notas(self):
        """La nota sigue a la actividad aunque otro registro pase a ser el principal, y no cambia ninguna cifra."""
        with bd.abrir() as c:
            c.execute("DELETE FROM correccion")
        self.addCleanup(lambda: cambios.corregir({"fuente": "intervals", "id": "9", "cambios": {"nota": None, "animo": None}}))
        bd.guardar_origen([f("intervals", "9", "10:00:00")])
        unir.recalcular()
        manda = lambda **c: cambios.corregir({"fuente": "intervals", "id": "9", "cambios": c})
        manda(nota="  Piernas pesadas  ", animo=3)
        self.assertEqual(datos.todo()["acts"][0]["w"], [3, "Piernas pesadas", 0])
        bd.guardar_origen([f("strava", "8", "10:00:05")])
        unir.recalcular()
        a = datos.todo()["acts"]
        self.assertEqual((len(a), a[0]["id"], a[0]["w"]), (1, "strava-8", [3, "Piernas pesadas", 1]))
        for mal in ({"animo": 5}, {"animo": True}, {"animo": 2.5}, {"nota": "   "}, {"nota": "x" * 1001}, {"nota": 7}):
            with self.assertRaises(cambios.Fallo):
                manda(**mal)
        manda(nota=None, animo=None)
        self.assertNotIn("w", datos.todo()["acts"][0])

    def test_una_lista_vacia_no_borra_nada(self):
        self.strava([[self.una(1), self.una(2)]])
        self.strava([[]])
        self.assertEqual(self.ids(), {"1", "2"})

    def test_la_ficha_aguanta_un_registro_recien_borrado(self):
        self.strava([[self.una(1)]])
        unir.recalcular()
        i = datos.todo()["acts"][0]["id"]
        with bd.abrir() as c:
            c.execute("DELETE FROM origen")
        self.assertEqual(datos.detalle(i)["origenes"], [])

    def test_recalcular_sin_cambios_no_escribe(self):
        self.strava([[self.una(1), self.una(2)]])
        unir.recalcular()
        with bd.abrir() as c:
            antes = c.execute("PRAGMA data_version").fetchone()[0]
            unir.recalcular()
            self.assertEqual(c.execute("PRAGMA data_version").fetchone()[0], antes)

    def test_recortar_en_intervals(self):
        bd.guardar_origen([f("intervals", "i1", "10:00:00", km=20.0)])
        with bd.abrir() as c:
            c.execute("INSERT OR REPLACE INTO detalle(fuente,id,series) VALUES('intervals','i1','{}')")
        a = {"id": "i1", "start_date_local": "2026-05-01T10:00:00", "type": "Run", "moving_time": 3600, "distance": 10000}
        with mock.patch.object(intervals, "_get", lambda ruta, **p: [a] if ruta.endswith("activities") else []):
            intervals.sincronizar()
        with bd.abrir() as c:
            self.assertIsNone(c.execute("SELECT 1 FROM detalle WHERE fuente='intervals' AND id='i1'").fetchone())

    def test_un_fallo_de_strava_no_se_apunta_como_vacio(self):
        self.strava([[self.una(1)]])
        unir.recalcular()
        self.strava([[self.una(1)]], detalle=RuntimeError("HTTP 503"))
        self.assertEqual(self.ids("detalle"), set())
        self.strava([[self.una(1)]])
        self.assertEqual(self.ids("detalle"), {"1"}, "si no existe, sí: para no pedirla más")

    def test_sin_permiso_en_strava(self):
        for codigo, error in ((400, SinPermiso), (500, RuntimeError)):
            with mock.patch.object(strava, "pedir", side_effect=RuntimeError(f"HTTP {codigo}")), self.assertRaises(error):
                strava.token()

    def test_borrar_en_intervals(self):
        bd.guardar_origen([{**f("intervals", i, "10:00:00"), "inicio": d + "T10:00:00"}
                           for i, d in (("i0", "2020-01-01"), ("i1", "2026-05-01"), ("i2", "2026-05-02"))])
        a = {"id": "i1", "start_date_local": "2026-05-01T10:00:00", "type": "Run"}
        for lista, quedan in (([], {"i0", "i1", "i2"}), ([a], {"i0", "i1"})):
            with mock.patch.object(intervals, "_get", lambda ruta, lista=lista, **p: lista if ruta.endswith("activities") else []):
                intervals.sincronizar(True)
            self.assertEqual(self.ids(), quedan)

    def test_mejor_esfuerzo_reciente(self):
        hoy = time.time()
        dia = lambda n: time.strftime("%Y-%m-%dT10:00:00", time.localtime(hoy - n * 86400))
        bd.guardar_origen([{**f("strava", i, "10:00:00"), "inicio": dia(n)} for i, n in (("r1", 200), ("r2", 30), ("r3", 3))])
        with bd.abrir() as c:
            c.executemany("INSERT OR REPLACE INTO detalle(fuente,id,resumen,series) VALUES('strava',?,?,'{}')",
                          [(i, json.dumps({"esfuerzos": [["5K", 5000, s]], "parciales": []})) for i, s in (("r1", 1200), ("r2", 1300), ("r3", 1350))])
        unir.recalcular()
        t = datos.todo()
        self.assertEqual((t["esfuerzos"]["5K"][0], t["recientes"]["5K"]), ([1200, "strava-r1"], [1300, "strava-r2"]))

    def test_el_mismo_ejercicio_dos_veces(self):
        e = lambda t, kg, n: {"title": t, "sets": [{"weight_kg": kg, "reps": n, "type": "normal"}]}
        w = {"id": "s", "start_time": "2026-05-01T10:00:00Z", "exercises": [e("Press", 100, 5), e("Remo", 60, 10), e("Press", 60, 15)]}
        with mock.patch.object(hevy, "_get", return_value={"workouts": [w], "page_count": 1}):
            hevy.sincronizar(True)
        self.assertEqual([x[1:5] for x in datos.todo()["fuerza"]], [["Press", 100, 5, 1400], ["Remo", 60, 10, 600]])


class Acceso(unittest.TestCase):
    O = {"origin": "http://localhost:8080"}

    def setUp(self):
        bd.preparar()
        with bd.abrir() as c:
            c.execute("DELETE FROM intento")
        bd.guardar("totp", None)
        acceso.poner_clave(CLAVE)
        self.c = TestClient(app.crear(), base_url="http://localhost:8080", follow_redirects=False)

    def test_un_plan_largo_cabe_y_sin_sesion_no(self):
        self.addCleanup(bd.guardar, "plan", None)
        s = [{"d": "2027-01-04", "f": "correr", "n": f"Sesión {i}", "m": 30, "x": "ñ" * 1000} for i in range(60)]
        manda = lambda n: self.c.post("/api/ajustes", json={"plan": {"n": "Largo", "s": s, "relleno": "a" * n}}, headers=self.O).status_code
        self.assertEqual(manda(0), 401)
        self.assertEqual(self.c.post("/acceso", json={"clave": "a" * 70000}, headers=self.O).status_code, 413)
        self.entrar()
        self.assertEqual((manda(0), manda(600000)), (200, 413))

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

    def test_peticiones_rotas(self):
        cab = {**self.O, "content-type": "application/json"}
        for crudo in ('{"clave": "\\ud800"}', "[" * 20000, '{"clave": 1e400}', '{"clave": NaN}', "[]", "{"):
            r = self.c.post("/acceso", content=crudo, headers=cab)
            self.assertEqual(r.status_code, 400, crudo[:30])
            self.assertIn("content-security-policy", r.headers)
        self.entrar()
        self.assertEqual(self.c.post("/api/conectar", json={"fuente": []}, headers=self.O).status_code, 400)

    def test_un_fallo_inesperado_no_cuenta_nada_y_lleva_las_cabeceras(self):
        self.entrar()
        with mock.patch.object(datos, "rutas", side_effect=RuntimeError("detalle interno")), self.assertLogs("folgo", "ERROR"):
            r = self.c.get("/api/rutas")
        self.assertEqual(r.status_code, 500)
        self.assertNotIn("interno", r.text)
        self.assertIn("content-security-policy", r.headers)

    def test_cerrar_una_sola_sesion(self):
        self.entrar()
        otra = dict(self.c.cookies)
        self.c.cookies.clear()
        self.entrar()
        ss = {s["esta"]: s["id"] for s in self.c.get("/api/seguridad").json()["sesiones"]}
        cierra = lambda i: self.c.post("/api/seguridad/cerrar-otras", json={"id": i}, headers=self.O).status_code
        self.assertEqual(cierra(ss[True]), 404, "la propia no se cierra desde aquí")
        self.assertEqual([cierra(ss[False]), cierra(ss[False])], [200, 404])
        self.assertEqual(self.c.get("/api/datos").status_code, 200)
        self.c.cookies.clear()
        self.c.cookies.update(otra)
        self.assertEqual(self.c.get("/api/datos").status_code, 401)

    def test_pegar_la_clave_con_un_espacio(self):
        self.assertEqual(self.entrar(f" {CLAVE}\n").status_code, 200)
        self.assertEqual(self.entrar(CLAVE.replace("-", " ")).status_code, 401, "los de en medio cuentan")
        self.assertEqual(self.entrar(" ").status_code, 401)
        acceso.poner_clave(f"{CLAVE} ")
        self.assertTrue(acceso.clave_bien(CLAVE))
        sal = b"1" * 16       # guardada con espacio por una versión anterior
        bd.guardar("clave", {"sal": sal.hex(), "resumen": acceso._scrypt(f"{CLAVE} ", sal).hex()})
        self.assertTrue(acceso.clave_bien(f"{CLAVE} "))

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

    def test_una_conexion_ipv6_es_una_sola(self):
        ip = lambda x: app._ip(mock.Mock(headers={}, client=mock.Mock(host=x)))
        self.assertEqual(ip("2001:db8::1"), ip("2001:db8::ffff:2"))
        self.assertNotEqual(ip("2001:db8::1"), ip("2001:db8:0:1::1"))
        self.assertEqual([ip(x) for x in ("192.0.2.7", "::ffff:192.0.2.7", "testclient")], ["192.0.2.7", "192.0.2.7", "testclient"])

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
        ficha = lambda: self.c.get("/api/actividad/strava-900").json()["corregido"]
        antes = self.c.get("/api/datos").json()["acts"]
        self.assertEqual(ficha(), [])
        self.assertEqual(manda({"km": 0, "nombre": "Otra", "nota": "x"}), 200)
        self.assertEqual(self.c.get("/api/datos").json()["acts"][0]["km"], 0)
        self.assertEqual(ficha(), [["strava", "900", ["nombre", "km"]]], "la nota no es una corrección")
        self.assertEqual(manda({"km": None, "nombre": None, "nota": None}), 200)
        self.assertEqual((ficha(), self.c.get("/api/datos").json()["acts"]), ([], antes), "todo como llegó")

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
        self.assertEqual(datos.repetidas(), [], "dos veces aún no es costumbre")
        bd.guardar_origen([f("strava", "4", "20:00:00", traza=codificar(ida))])
        unir.recalcular()
        (i, _, ids), = datos.repetidas()
        self.assertEqual((i, ids), ("strava-4", [v[0] for v in datos.detalle("strava-4")["veces"]]), "cuenta lo mismo que la ficha")
        self.assertEqual(len(ids), 3)
        with mock.patch.object(datos, "habituales", side_effect=AssertionError("no hacía falta calcularlo otra vez")):
            self.assertEqual(datos.repetidas()[0][2], ids)
        with bd.abrir() as c:
            c.execute("DELETE FROM actividad WHERE id='strava-1'")
        self.assertEqual(datos.repetidas(), [], "si falta una, se vuelve a contar")
        unir.recalcular()
        bd.guardar_origen([f("strava", i, f"{h}:00:00", "Soccer", traza=codificar(otra)) for i, h in (("5", "09"), ("6", "13"), ("7", "18"))])
        unir.recalcular()
        self.assertEqual(len(datos.repetidas()), 1, "un partido con GPS no es una ruta")

    def test_reloj_que_siguio_grabando(self):
        """Recortada en Strava: ni el mapa, ni el pulso, ni las zonas salen del archivo que sigue con la vuelta en coche."""
        from folgo.fuentes.archivos import codificar
        paseo = [(43 + i / 2000, -8) for i in range(46)]                       # 2,5 km
        coche = paseo + [(43.0225 + i / 200, -8 + (i % 2) / 5000) for i in range(1, 60)]      # y 33 km más, sin saltos grandes
        bd.guardar_origen([f("strava", "1", "08:00:00", "Hike", seg=2900, km=2.5, traza=codificar(paseo), pulso=110) | {"total": 4200},
                           f("archivo", "f1", "08:00:00", "Hike", seg=6900, km=8.5, traza=codificar(coche), pulso=90)])
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,series) VALUES('archivo','f1',?)",
                      (json.dumps({"time": [0, 100, 6900], "heartrate": [100, 100, 70], "distance": [0, 200, 35000]}),))
        unir.recalcular()
        with bd.abrir() as c:
            self.assertEqual(c.execute("SELECT traza FROM actividad").fetchone()[0], codificar(paseo))
        self.assertNotIn("z", datos.todo()["acts"][0])
        d = datos.detalle("strava-1")
        self.assertIsNone(d["series"])
        self.assertEqual([o["sigue"] for o in d["origenes"]], [False, True])
        buena = {"time": [0, 60, 120], "heartrate": [110, 110, 110]}
        with mock.patch.object(strava, "_series", return_value=(buena, False)) as pide:
            strava._series_que_faltan("x")
            strava._series_que_faltan("x")
        pide.assert_called_once_with("x", "1")
        unir.recalcular()
        self.assertEqual(sum(datos.todo()["acts"][0]["z"]), 120)
        self.assertEqual(datos.detalle("strava-1")["series"], buena)

    def test_archivo_sin_pulso(self):
        """La copia del archivo no trae pulso: se pide a Strava, una sola vez."""
        bd.guardar_origen([f("strava", "1", "08:00:00", "VirtualRide", seg=900, km=7, pulso=99), f("archivo", "f1", "08:00:00", "VirtualRide", seg=900, km=7)])
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,series) VALUES('archivo','f1',?)", (json.dumps({"time": [0, 900], "distance": [0, 7000]}),))
        unir.recalcular()
        self.assertNotIn("z", datos.todo()["acts"][0])
        with mock.patch.object(strava, "_series", return_value=({"time": [0, 60, 120], "heartrate": [99, 99, 99]}, False)) as pide:
            strava._series_que_faltan("x")
            unir.recalcular()
            strava._series_que_faltan("x")
        pide.assert_called_once_with("x", "1")
        self.assertEqual(sum(datos.todo()["acts"][0]["z"]), 120)

    def test_tramo_en_coche(self):
        from folgo.rutas import en_coche
        def serie(*tramos):                       # (segundos, km/h), un punto cada 5 s
            t, m = [0], [0.0]
            for seg, v in tramos:
                for _ in range(seg // 5):
                    t.append(t[-1] + 5)
                    m.append(m[-1] + v / 3.6 * 5)
            return t, m
        t, m = serie((1800, 4), (300, 40), (900, 4))
        (ini, fin, metros), = en_coche(t, m)
        self.assertAlmostEqual(ini, 1800, delta=5)
        self.assertAlmostEqual(fin, 2100, delta=5)
        self.assertAlmostEqual(metros, 3333, delta=60)
        self.assertEqual(en_coche(*serie((1800, 4), (200, 19), (600, 12))), [], "corriendo rápido no es ir en coche")
        self.assertEqual(en_coche(*serie((1800, 4), (60, 45), (600, 4))), [], "un minuto suelto no basta")
        s = serie((600, 4), (600, 4))
        self.assertEqual(en_coche(s[0], [x + (1500 if i > 120 else 0) for i, x in enumerate(s[1])]), [], "un salto del GPS")
        self.assertEqual(en_coche([], []), [])
        self.assertEqual(en_coche([0, None, 10], [0, 5, None]), [])

        km = round(m[-1] / 1000, 3)
        bd.guardar_origen([f("strava", "1", "08:00:00", "Walk", seg=3000, km=km), f("strava", "2", "12:00:00", "Ride", seg=3000, km=km)])
        with bd.abrir() as c:
            c.executemany("INSERT INTO detalle(fuente,id,series) VALUES('strava',?,?)", [(i, json.dumps({"time": t, "distance": m})) for i in "12"])
        unir.recalcular()
        q = lambda: [a["q"] for a in datos.todo()["acts"]]
        self.assertEqual(q(), [["coche"], []], "en bici no se avisa")
        self.assertEqual(datos.detalle("strava-1")["coche"], [[ini, fin, metros]])
        cambios.corregir({"fuente": "strava", "id": "1", "cambios": {"km": 3.0}})
        self.assertEqual(q(), [[], []])
        self.assertEqual(datos.detalle("strava-1")["coche"], [])
        cambios.corregir({"fuente": "strava", "id": "1", "cambios": {"km": None}})
        self.assertEqual(q(), [["coche"], []], "al volver a lo original, vuelve el aviso")
        cambios.corregir({"fuente": "strava", "id": "1", "cambios": {"vista": True}})
        self.assertEqual(q(), [[], []])

    def test_quitar_el_tramo_en_coche(self):
        from folgo.rutas import decodificar, largo
        t, m, p = [0], [0.0], [[43.0, -8.0]]
        for seg, v in ((1800, 4), (300, 40), (900, 4)):
            for _ in range(seg // 5):
                t.append(t[-1] + 5)
                m.append(m[-1] + v / 3.6 * 5)
                p.append([round(43 + m[-1] / 111320, 5), -8.0])
        bd.guardar_origen([f("strava", "1", "08:00:00", "Walk", seg=3000, km=round(m[-1] / 1000, 3), kcal=300, traza=codificar(p))])
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,series,resumen) VALUES('strava','1',?,?)", (json.dumps(
                {"time": t, "distance": m, "latlng": p, "heartrate": [100] * len(t)}), json.dumps({"parciales": [[1000, 90, 100]], "esfuerzos": []})))
        unir.recalcular()
        antes = datos.todo()["acts"][0]
        poner = lambda v: cambios.corregir({"fuente": "strava", "id": "1", "cambios": {"sincoche": v}})
        poner(True)
        a, d = datos.todo()["acts"][0], datos.detalle("strava-1")
        self.assertAlmostEqual(a["km"], 3.0, delta=.1)
        self.assertAlmostEqual(a["m"], 2700, delta=10)
        self.assertAlmostEqual(a["c"], 270, delta=2)
        self.assertEqual((a["q"], d["coche"], d["parciales"], d["corregido"]), ([], [], [], [["strava", "1", ["sincoche"]]]))
        self.assertAlmostEqual(largo(d["traza"], a["km"]), 3.0, delta=.1)
        s = d["series"]
        self.assertAlmostEqual(s["time"][-1], 2700, delta=10)
        self.assertAlmostEqual(s["distance"][-1] / 1000, a["km"], delta=.01)
        self.assertEqual({len(v) for v in s.values()}, {len(decodificar(d["traza"]))})
        self.assertEqual(s["time"], sorted(s["time"]))
        cambios.corregir({"fuente": "strava", "id": "1", "cambios": {"km": 2.5}})
        self.assertEqual(datos.todo()["acts"][0]["km"], 2.5, "lo puesto a mano manda")
        cambios.corregir({"fuente": "strava", "id": "1", "cambios": {"km": None, "sincoche": None}})
        self.assertEqual(datos.todo()["acts"][0], antes)

    def test_calorias_de_una_actividad_recortada(self):
        def kcal(p, larga, a_mano=None):
            filas = [{**f("strava", "1", "08:00:00", "Walk", seg=2200, km=2.1, kcal=p), "total": 2500},
                     f("intervals", "2", "08:00:00", "Walk", seg=10000, km=5.4, kcal=larga)]
            return unir.fundir(filas, correcciones=a_mano)["kcal"]
        self.assertEqual(kcal(920, 920), 230, "Strava deja las de la grabación entera")
        self.assertEqual(kcal(200, 920), 200, "ya venían recalculadas")
        self.assertEqual(kcal(None, 920), 230)
        self.assertEqual(kcal(920, 920, {("strava", "1"): {"kcal": 300}}), 300, "lo puesto a mano manda")
        misma = [f("strava", "1", "08:00:00", kcal=600), f("intervals", "2", "08:00:00", kcal=600, seg=3700)]
        self.assertEqual(unir.fundir(misma)["kcal"], 600)

    def test_elegir_trazado(self):
        from folgo.fuentes.archivos import codificar
        from folgo.rutas import elegir
        fino, basto = codificar([(43 + i / 2000, -8) for i in range(46)]), codificar([(43 + i / 200, -8) for i in range(6)])
        largo = codificar([(43 + i / 200, -8) for i in range(60)])
        self.assertEqual(elegir([basto, fino, largo], 2.6), fino, "si las dos cuadran, la más detallada")
        self.assertEqual(elegir([basto, largo], 2.6), basto)
        self.assertIsNone(elegir([largo], 2.6), "mejor sin ruta que con una falsa")
        self.assertEqual(elegir([codificar([(43, -8), (43.02, -8), (43.1, -8)])], 2.3) is not None, True, "un salto suelto ya no se dibuja")
        self.assertEqual(elegir([basto, fino], None), fino)
        self.assertIsNone(elegir([], 5))

    def test_strava_pide_solo_las_series_que_faltan(self):
        bd.guardar_origen([f("strava", "1", "08:00:00", pulso=150), f("strava", "2", "12:00:00", pulso=150), f("strava", "3", "16:00:00")])
        unir.recalcular()
        with bd.abrir() as c:
            c.execute("INSERT INTO detalle(fuente,id,series) VALUES('strava','1','{}')")
        with mock.patch.object(strava, "_get", return_value=({"time": {"data": [0, 5]}, "heartrate": {"data": [90, 91]}}, False)) as g:
            strava._series_que_faltan("x")
            strava._series_que_faltan("x")
        self.assertEqual([k.args[1] for k in g.call_args_list], ["/activities/2/streams"])

    def test_mejores_vatios(self):
        t = list(range(0, 1501, 5))
        rampa = [100 + 10 * (x // 60) for x in t]                      # 10 W más cada minuto; el último entero, a 340
        media, uno, cinco, veinte, hora = unir.mejores_vatios(t, rampa)
        self.assertEqual((uno, cinco, veinte, hora), (340, 320, 245, None))
        self.assertAlmostEqual(media, 220, delta=2)
        self.assertEqual(unir.mejores_vatios([0, 60, 120, 1800, 1860, 1920], [200] * 6)[:3], [200, 200, 80], "un corte largo no suma, y de la media no resta")
        self.assertEqual(unir.mejores_vatios([0, 1, 2], [None, 200, 200])[0], 100)
        self.assertEqual(unir.mejores_vatios([0, 60, 60, 120, 90], [200] * 5)[:2], [200, 200], "segundos repetidos o desordenados")
        for t, w in (([0, 60], [0, 0]), ([], []), ([0], [200]), ([0, 60], [None, None])):
            self.assertIsNone(unir.mejores_vatios(t, w))

    def test_carga_con_vatios_si_no_hay_pulso(self):
        a = {"carga": None, "seg": 3600, "pulso": None, "deporte": "VirtualRide"}
        self.assertEqual(datos._carga(a, 50, 190, [100, 0], 200), 25)
        self.assertEqual(datos._carga(a, 50, 190, [200, 0], 200), 100)
        self.assertEqual(datos._carga(a, 50, 190, [200, 0], None), 45, "sin FTP, por la duración")
        self.assertEqual(datos._carga(a | {"carga": 61}, 50, 190, [200, 0], 200), 61, "manda la que trae la fuente")

    def test_los_vatios_se_promedian_al_reducir(self):
        from folgo.fuentes import reducir
        s = reducir({"time": list(range(2400)), "watts": [100, 300] * 1200, "heartrate": [120] * 2400})
        self.assertEqual((len(s["time"]), set(s["watts"]), set(s["heartrate"])), (1200, {200}, {120}))
        self.assertEqual(reducir({"time": [0, 1], "watts": [None, 90]})["watts"], [None, 90])

    def test_rodillo_y_reloj_a_la_vez(self):
        """El rodillo sube los vatios sin pulso y el reloj el pulso sin vatios: la ficha enseña las dos cosas."""
        bd.guardar_origen([f("strava", "1", "20:30:00", "VirtualRide", seg=1800, pulso=140, traza="_p~iF~ps|U_ulLnnqC"),
                           f("strava", "2", "20:31:00", "VirtualRide", seg=1700, km=14, traza="_p~iF~ps|U_ulLnnqC")])
        unir.recalcular()
        t = list(range(0, 1700, 10))
        reloj, rodillo = ({"time": t, "heartrate": [100 + x // 60 for x in t]}, False), ({"time": t, "watts": [170] * len(t)}, False)
        with mock.patch.object(strava, "_series", side_effect=lambda tok, i: reloj if i == "1" else rodillo) as pide:
            strava._series_que_faltan("x")
            strava._series_que_faltan("x")
        self.assertEqual(pide.call_count, 2, "las dos grabaciones, y una sola vez")
        unir.recalcular()
        a, = datos.todo()["acts"]
        self.assertEqual((a["v"], "z" in a), ([170, 170, 170, 170, None], True))
        s = datos.detalle(a["id"])["series"]
        self.assertEqual(s["watts"][0], 170)
        self.assertEqual(s["heartrate"][:3], [101, 101, 101], "el reloj empezó un minuto antes")
        self.assertEqual(datos.rutas(), [], "una ruta virtual no se pinta en tu mapa")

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
