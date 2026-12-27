"""Importador de ficheros. Todo lo que se lee aquí es inventado."""
import gzip
import io
import json
import os
import sqlite3
import struct
import tempfile
import time
import unittest
from unittest import mock
import zipfile

import pyzipper
from starlette.testclient import TestClient

from folgo import acceso, app, bd, config, datos, subida, unir
from folgo.fuentes import archivos, fit

T0 = 1767261600            # 2026-01-01 10:00 UTC, 11:00 en Madrid


def hacer_fit(tipo=4, n=60):
    def definicion(local, num, campos):
        return bytes([0x40 | local, 0, 0]) + struct.pack("<HB", num, len(campos)) + bytes(x for c in campos for x in c)
    t = T0 - fit.EPOCA
    b = definicion(0, 0, [(0, 1, 0)]) + bytes([0, tipo])
    b += definicion(1, 20, [(253, 4, 0x86), (0, 4, 0x85), (1, 4, 0x85), (3, 1, 2), (5, 4, 0x86), (2, 2, 0x84)])
    for i in range(n):
        b += b"\x01" + struct.pack("<IiiBIH", t + i * 10, int((40 + i * .0003) * 2**31 / 180), int(-3 * 2**31 / 180),
                                   120 + i % 10, i * 3300, (600 + 500) * 5)
    b += definicion(2, 18, [(253, 4, 0x86), (2, 4, 0x86), (5, 1, 0), (6, 1, 0), (7, 4, 0x86), (8, 4, 0x86), (9, 4, 0x86),
                            (11, 2, 0x84), (16, 1, 2), (17, 1, 2)])
    b += b"\x02" + struct.pack("<IIBBIIIHBB", t + 600, t, 1, 3, 600000, 590000, 194700, 150, 125, 0xFF)
    b += definicion(3, 34, [(253, 4, 0x86), (5, 4, 0x86)]) + b"\x03" + struct.pack("<II", t + 600, t + 600 + 7200)
    return struct.pack("<BBHI4sH", 14, 16, 0, len(b), b".FIT", 0) + b + b"\0\0"


TCX = b"""<?xml version="1.0"?><TrainingCenterDatabase xmlns="http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2">
<Activities><Activity Sport="Biking"><Id>2026-01-02T10:00:00Z</Id><Lap StartTime="2026-01-02T10:00:00Z">
<TotalTimeSeconds>1800</TotalTimeSeconds><DistanceMeters>12000</DistanceMeters><Calories>300</Calories>
<AverageHeartRateBpm><Value>130</Value></AverageHeartRateBpm><MaximumHeartRateBpm><Value>150</Value></MaximumHeartRateBpm>
</Lap></Activity></Activities></TrainingCenterDatabase>"""
GPX = """<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><name>Vuelta de prueba</name><type>running</type><trkseg>%s
</trkseg></trk></gpx>""" % "".join(f'<trkpt lat="{40 + i * .0003}" lon="-3"><ele>600</ele><time>2026-01-03T10:{i // 6:02}:{i % 6 * 10:02}Z</time></trkpt>'
                                   for i in range(60))


def hacer_zip(entradas, clave=None):
    b = io.BytesIO()
    if clave:
        with pyzipper.AESZipFile(b, "w", encryption=pyzipper.WZ_AES) as z:
            z.setpassword(clave.encode())
            for n, d in entradas.items():
                z.writestr(n, d)
    else:
        with zipfile.ZipFile(b, "w") as z:
            for n, d in entradas.items():
                z.writestr(n, d)
    return b.getvalue()


def tabla(cab, *filas):
    q = lambda v: '"' + str(v).replace('"', '""') + '"'
    return "\n".join(",".join(q(x) for x in f) for f in (cab, *filas))


def limpia():
    bd.preparar()
    with bd.abrir() as c:
        for t in ("origen", "detalle", "bienestar", "actividad", "intento"):
            c.execute(f"DELETE FROM {t}")
    for k in ("correcciones", "reglas", "manda", "sueltas", "importacion"):
        bd.guardar(k, None)


class Archivos(unittest.TestCase):
    def setUp(self):
        limpia()

    def importa(self, nombre, datos, clave=None):
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(datos if isinstance(datos, bytes) else datos.encode())
        try:
            return archivos.importar(f.name, nombre, clave)
        finally:
            os.unlink(f.name)

    def filas(self):
        with bd.abrir() as c:
            return [dict(r) for r in c.execute("SELECT * FROM origen ORDER BY inicio")]

    def dia(self, d):
        with bd.abrir() as c:
            return dict(c.execute("SELECT * FROM bienestar WHERE dia=?", (d,)).fetchone())

    def test_fit(self):
        self.importa("a.fit", hacer_fit())
        f, = self.filas()
        self.assertEqual((f["inicio"], f["deporte"], f["seg"], f["total"], f["km"], f["kcal"], f["pulso"]),
                         ("2026-01-01T12:00:00", "TrailRun", 590, 600, 1.947, 150, 125))
        self.assertEqual(f["pulso_max"], 129)       # la sesión no lo trae: sale de los puntos
        with bd.abrir() as c:
            s = json.loads(c.execute("SELECT series FROM detalle").fetchone()[0])
        self.assertEqual(len(s["time"]), 60)
        self.assertAlmostEqual(s["latlng"][0][0], 40, 4)
        self.assertEqual(s["altitude"][0], 600)

    def test_fit_que_no_es_entreno_o_esta_cortado(self):
        with self.assertRaises(archivos.NoSirve):
            self.importa("a.fit", hacer_fit(tipo=32))
        for corte in range(0, len(hacer_fit()), 97):
            list(archivos.de_fit(hacer_fit()[:corte]))

    def test_tcx_y_gpx(self):
        self.importa("a.tcx.gz", gzip.compress(TCX))
        self.importa("b.gpx", GPX)
        a, b = self.filas()
        self.assertEqual((a["deporte"], a["seg"], a["km"], a["kcal"], a["pulso"]), ("Ride", 1800, 12, 300, 130))
        self.assertEqual((b["nombre"], b["deporte"], b["inicio"], b["seg"]), ("Vuelta de prueba", "Run", "2026-01-03T11:00:00", 590))

    def test_xml_con_entidades_se_rechaza(self):
        mala = b'<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]>' + TCX.split(b"?>")[1]
        with self.assertRaises(archivos.NoSirve):
            self.importa("a.tcx", mala)

    def test_dos_veces_no_duplica(self):
        self.assertEqual(self.importa("a.fit", hacer_fit())["nuevas"], 1)
        self.assertEqual(self.importa("a.fit", hacer_fit())["nuevas"], 0)
        self.assertEqual(len(self.filas()), 1)

    def test_zip_de_strava(self):
        r = self.importa("e.zip", hacer_zip({
            "activities.csv": tabla(["ID", "Fecha", "Nombre", "Tipo", "Archivo"], [1, "x", "Trail inventado", "Carrera", "activities/1.fit.gz"]),
            "activities/1.fit.gz": gzip.compress(hacer_fit()), "routes/1.gpx": GPX, "foto.jpg": b"x"}))
        self.assertEqual((r["actividades"], r["errores"]), (1, 0))
        self.assertEqual(self.filas()[0]["nombre"], "Trail inventado")

    def test_strava_vuelto_a_comprimir_y_entrenos_sin_fichero(self):
        fila = lambda i, fecha, nombre, tipo, fichero="", seg=3000, m=5000: \
            [i, fecha, nombre, tipo, "", seg, 5, "", "", "", "", "", fichero, "", "", seg, seg - 100, m]
        r = self.importa("e.zip", hacer_zip({
            "export/activities.csv": tabla([f"c{i}" for i in range(18)],
                fila(1, "1 ene 2026, 10:00:00", "Pádel con amigos", "Tenis", "activities/1.fit"),
                fila(2, "16 sept 2025, 18:15:00", "Cinta a mano", "Carrera"),
                fila(3, "Dec 16, 2025, 6:15:00 PM", "Pesas", "Weight Training", m=0),
                fila(4, "en otro idioma", "Perdida", "Carrera")),
            "export/activities/1.fit": hacer_fit()}))
        self.assertEqual((r["nuevas"], r["errores"]), (3, 1), "la que no se entiende se cuenta, no se inventa")
        self.assertEqual([(x["inicio"], x["nombre"], x["deporte"], x["seg"], x["km"]) for x in self.filas()][:2],
                         [("2025-09-16T20:15:00", "Cinta a mano", "Run", 2900, 5), ("2025-12-16T19:15:00", "Pesas", "WeightTraining", 2900, None)])
        self.assertEqual((self.filas()[2]["nombre"], self.filas()[2]["deporte"]), ("Pádel con amigos", "Tennis"))

    def test_el_temblor_del_altimetro_no_es_subida(self):
        rampa = [100 + i / 4 + (i * 7 % 3 - 1) for i in range(1200)] + [400 - i / 4 + (i * 7 % 3 - 1) for i in range(1200)]
        self.assertAlmostEqual(archivos._subida(rampa), 300, delta=4)
        self.assertIsNone(archivos._subida([50, 51, 50, 49, 51] * 100))
        self.assertIsNone(archivos._subida([]))

    def test_un_zip_roto_dentro_no_para_lo_demas(self):
        r = self.importa("g.zip", hacer_zip({"roto.zip": b"PK\3\4 esto no es un zip", "a.fit": hacer_fit()}))
        self.assertEqual((r["nuevas"], r["errores"]), (1, 1))

    def test_otro_fichero_del_mismo_entreno_no_empeora_lo_que_hay(self):
        self.importa("a.fit", hacer_fit())
        antes = self.filas()[0]["deporte"]
        f = {**self.filas()[0], "deporte": "Workout"}
        imp = archivos.Importacion()
        imp._acts([(f, {"time": [0, 1], "altitude": [1, 2]})])
        imp.guarda()
        self.assertEqual(self.filas()[0]["deporte"], antes)
        with bd.abrir() as c:
            self.assertIn("heartrate", c.execute("SELECT series FROM detalle").fetchone()[0])

    def test_un_xml_enorme_dice_que_hacer(self):
        with mock.patch.object(archivos, "MAX_XML", 100):
            with self.assertRaisesRegex(archivos.NoSirve, "FIT"):
                self.importa("a.gpx", GPX)
            self.assertEqual(self.importa("a.zip", hacer_zip({"a.gpx": GPX, "a.fit": hacer_fit()}))["errores"], 1)

    def test_xiaomi_con_clave(self):
        entreno = {"start_time": T0, "end_time": T0 + 3700, "duration": 3600, "distance": 10000, "calories": 500,
                   "avg_hrm": 140, "max_hrm": 160, "timezone": 4}
        noche = {"sleep_deep_duration": 60, "sleep_light_duration": 240, "sleep_rem_duration": 90}
        z = hacer_zip({
            "1_MiFitness_hlth_center_sport_record.csv": tabla(["Uid", "Key", "Time", "Value"], [1, "outdoor_running", T0, json.dumps(entreno)]),
            "1_MiFitness_hlth_center_aggregated_fitness_data.csv": tabla(
                ["Uid", "Tag", "Key", "Time", "Value"], [1, "daily_report", "sleep", 1767225600, json.dumps(noche)],
                [1, "daily_report", "steps", 1767225600, '{"steps":9000}'])}, "secreta")
        for clave in (None, "otra"):
            with self.assertRaises(archivos.ClaveMala):
                self.importa("x.zip", z, clave)
        self.importa("x.zip", z, "secreta")
        f, = self.filas()
        self.assertEqual((f["inicio"], f["deporte"], f["km"], f["pulso"]), ("2026-01-01T11:00:00", "Run", 10, 140))
        d = self.dia("2026-01-01")
        self.assertEqual((d["sueno"], d["rem"], d["pasos"]), (390 * 60, 5400, 9000))

    def test_una_fila_rara_no_tira_las_demas(self):
        bueno = lambda i: json.dumps({"start_time": T0 + i * 86400, "duration": 3600, "distance": 10000, "timezone": 4})
        r = self.importa("hlth_center_sport_record.csv", tabla(["Uid", "Key", "Time", "Value"], *[[1, "outdoor_running", T0, bueno(i)] for i in range(3)], [1, "x", T0, ""]))
        self.assertEqual((r["actividades"], r["errores"]), (3, 1))
        h = lambda i, resumen: {"startTime": (T0 + i * 86400) * 1000, "sportType": 4, "totalTime": 3600000, "totalDistance": 10000, "summaryData": resumen}
        r = self.importa("b.zip", hacer_zip({"Motion path detail data & description/motion path detail data.json": json.dumps([h(5, "{}"), h(6, ""), h(7, "{}")])}))
        self.assertEqual((r["actividades"], r["errores"]), (2, 1))

    def test_sin_sitio_en_el_disco_se_dice_y_se_puede_repetir(self):
        lleno = mock.patch.object(bd, "guardar_origen", side_effect=sqlite3.OperationalError("disk is full"))
        with tempfile.NamedTemporaryFile(delete=False) as f:
            f.write(hacer_fit())
        try:
            with lleno, mock.patch.object(unir, "recalcular", side_effect=sqlite3.OperationalError("disk is full")):
                subida.leer("a.fit", None, f.name)
            self.assertEqual(subida.estado()["fase"], "error")
        finally:
            os.unlink(f.name)

    def test_huawei(self):
        track = "\n".join(f"tp=lbs;k={i};lat={40 + i * .0003};lon=-3.0;alt=0.0;t={T0 + i * 10}.0;\ntp=h-r;k={(T0 + i * 10) * 1000};v={130 + i % 5};"
                          for i in range(60)) + "\ntp=lbs;k=61;lat=90.0;lon=-80.0;alt=0.0;t=0.0;"
        d = [{"startTime": T0 * 1000, "totalTime": 600000, "totalDistance": 1950, "totalCalories": 120000, "sportType": 4,
              "timeZone": "+0200", "attribute": f"HW_EXT_TRACK_DETAIL@is{track}&&HW_EXT_TRACK_SIMPLIFY@is{{}}"},
             {"startTime": (T0 + 90000) * 1000, "timeZone": "+0100", "detailData": "",
              "summaryData": json.dumps({"totalTime": 1200000, "sportType": 5, "totalDistance": 1500})},
             {"startTime": (T0 + 180000) * 1000, "timeZone": "+0100", "detailData": "", "subType": 224,
              "summaryData": json.dumps({"totalTime": 5400000, "sportType": 224, "trackType": 5})},
             {"startTime": (T0 + 270000) * 1000, "timeZone": "+0100", "detailData": "", "subType": 4,
              "summaryData": json.dumps({"totalTime": 21600000, "sportType": 258, "trackType": 4, "totalDistance": 3000, "avgHeartRate": 0})}]
        self.importa("h.zip", hacer_zip({"Motion path detail data & description/motion path detail data.json": json.dumps(d)}, "k"), "k")
        a, b, p = self.filas()              # la «carrera» de seis horas del móvil no entra
        self.assertEqual(p["deporte"], "Padel")
        self.assertEqual((a["inicio"], a["deporte"], a["km"], a["kcal"], a["pulso"], a["pulso_max"]),
                         ("2026-01-01T12:00:00", "Run", 1.95, 120, 132, 134))
        self.assertTrue(a["traza"])
        self.assertEqual((b["deporte"], b["seg"]), ("Walk", 1200))

    def test_huawei_dias(self):
        ini = 1767308400000                         # 2 de enero a las 00:00 en +0100
        def p(clave, minuto, valor="", dura=1):
            t = ini + minuto * 60000
            return {"timeZone": "+0100", "samplePoints": [{"key": clave, "startTime": t, "endTime": t + dura * 60000, "value": json.dumps(valor)}]}
        S = "PROFESSIONAL_SLEEP_"
        uno = [p(S + "SHALLOW", m) for m in range(-60, 200)] + [p(S + "SHALLOW", 10), p(S + "WAKE", 200), p(S + "NOON", 960, dura=30)]
        dos = [p(S + "DEEP", 201, dura=60), p(S + "DREAM", 261, dura=40), {"samplePoints": None},
               *(p("HEART_RATE_VARIABILITY", m, {"heartRateVariabilityRMSSD": v}) for m, v in ((60, 70), (70, 81), (80, 70), (90, 81), (1500, 99), (100, 75.5))),
               p("RESTING_HEART_RATE", 700, {"restBpm": 55}), p("RESTING_HEART_RATE", 300, {"restBpm": 61}),
               p("SPORT_GOAL_ACHIEVEMENT_DATA", 0, {"stepUserValue": 5000})]
        mov = [{"recordDay": 20260102, "sportDataUserData": [{"deviceCode": 1, "sportBasicInfos": [{"steps": 4000}, {"steps": 3000}]},
                                                              {"deviceCode": 2, "sportBasicInfos": [{"steps": 6500}]}]}]
        c = "Health detail data & description/health detail data"
        siesta = [p(S + "NOON", 900)] * 250 + [p(S + "WAKE", 262)]       # empieza sin nada que sumar, pero es de sueño
        dos = siesta + dos
        pulso = [p("DYNAMIC_HEART_RATE", m, {"bpm": 60}) for m in range(400)] + [{"samplePoints": None}]     # ni se llega a leer
        r = self.importa("h.zip", hacer_zip({f"{c}0_0.json": json.dumps(pulso), f"{c}1_0.json": json.dumps(uno), f"{c}2_0.json": json.dumps(dos),
                                             "Sport per minute merged data & description/sport per minute merged data2.json": json.dumps(mov)}))
        self.assertEqual((r["dias"], r["errores"], r["ignorados"]), (1, 1, 1))
        d = self.dia("2026-01-02")
        self.assertEqual((d["ligero"], d["profundo"], d["rem"], d["sueno"]), (15600, 3600, 2400, 21600), "ni siesta, ni despierto, ni repetidos")
        self.assertEqual((d["hrv"], d["reposo"], d["pasos"]), (75.5, 55, 7000))

    def test_garmin_y_zip_dentro_de_zip(self):
        resumen = [{"summarizedActivitiesExport": [{"name": "Prueba", "activityType": "trail_running", "startTimeGmt": T0 * 1000.0,
                    "startTimeLocal": (T0 + 7200) * 1000.0, "duration": 600000.0, "distance": 194700.0, "calories": 627.6, "avgHr": 125.0}]}]
        r = self.importa("g.zip", hacer_zip({
            "DI_CONNECT/DI-Connect-Fitness/x_summarizedActivities.json": json.dumps(resumen),
            "DI_CONNECT/DI-Connect-Wellness/x_sleepData.json": json.dumps([{"calendarDate": "2026-01-01", "deepSleepSeconds": 3600, "lightSleepSeconds": 14400, "remSleepSeconds": 5400}]),
            "DI_CONNECT/DI-Connect-Aggregator/UDSFile_x.json": json.dumps([{"calendarDate": "2026-01-01", "totalSteps": 8000, "restingHeartRate": 50}]),
            "DI_CONNECT/subidos.zip": hacer_zip({"a.fit": hacer_fit(), "b.fit": hacer_fit(tipo=32)})}))
        self.assertEqual((r["nuevas"], r["errores"]), (1, 0))      # el resumen y el FIT son el mismo entreno
        self.assertEqual(self.filas()[0]["kcal"], 150)
        d = self.dia("2026-01-01")
        self.assertEqual((d["sueno"], d["pasos"], d["reposo"]), (23400, 8000, 50))

    def test_zepp(self):
        self.importa("z.zip", hacer_zip({
            "SPORT/SPORT_1.csv": "\ufeff" + tabla(["type", "startTime", "sportTime(s)", "distance(m)", "calories(kcal)"], [1, "2026-01-01 10:00:00+0000", 1800, 5000, 300]),
            "SLEEP/SLEEP_1.csv": tabla(["date", "deepSleepTime", "shallowSleepTime", "REMTime"], ["2026-01-01", 60, 240, 90])}))
        self.assertEqual((self.filas()[0]["inicio"], self.filas()[0]["km"]), ("2026-01-01T11:00:00", 5))
        self.assertEqual(self.dia("2026-01-01")["sueno"], 23400)

    def test_el_archivo_no_pisa_lo_bueno(self):
        bd.guardar_bienestar([{"dia": "2026-01-01", "sueno": 20000, "pasos": 5000}])
        bd.guardar_bienestar([{"dia": "2026-01-01", "sueno": 9999, "profundo": 100, "pasos": 1, "reposo": 48}], completa=True)
        d = self.dia("2026-01-01")
        self.assertEqual((d["sueno"], d["profundo"], d["pasos"], d["reposo"]), (20000, None, 5000, 48))
        bd.guardar_bienestar([{"dia": "2026-01-01", "sueno": 21000}])     # la API sí manda, pero un hueco no borra
        d = self.dia("2026-01-01")
        self.assertEqual((d["sueno"], d["reposo"]), (21000, 48))
        bd.guardar_bienestar([{"dia": "2026-01-01", "pasos": 11000}], completa=True)
        self.assertEqual(self.dia("2026-01-01")["pasos"], 11000, "el día de la exportación venía a medias")

    def test_bomba(self):
        with mock.patch.object(archivos, "MAX_TOTAL", 1000), self.assertRaises(archivos.NoSirve):
            self.importa("b.zip", hacer_zip({"a.json": "0" * 5000}))
        self.assertRaises(archivos.NoSirve, self.importa, "b.zip", b"PK\x03\x04roto")
        # un .gz pequeño que se hincha al abrirlo
        with mock.patch.object(archivos, "MAX_FICHERO", 5000), self.assertRaises(archivos.NoSirve):
            self.importa("a.tcx.gz", gzip.compress(b"<a>" + b" " * 10**6 + b"</a>"))


    def test_la_ficha_usa_la_ruta_guardada_sin_llamar_a_strava(self):
        self.importa("a.fit", hacer_fit())
        bd.guardar_origen([{**self.filas()[0], "fuente": "strava", "id": "7", "traza": None}])
        unir.recalcular()
        with mock.patch.object(datos.strava, "activa", return_value=True), \
                mock.patch.object(datos.strava, "series", side_effect=AssertionError):
            d = datos.detalle("strava-7")
        self.assertEqual(len(d["series"]["time"]), 60)

    def test_ficheros_trucados(self):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_BZIP2) as z:
            z.writestr("a.csv", "0" * 10**6)
        casos = {"a.zip": b.getvalue(), "utf16.gpx": GPX.encode("utf-16"),
                 "linea.csv": '"' + "x" * (archivos.MAX_LINEA + 5),
                 "x_sleepdata.json": "[" + "[]," * (archivos.MAX_JSON // 3) + "[]]"}
        for nombre, contenido in casos.items():
            with self.subTest(nombre), self.assertRaises(archivos.NoSirve):
                self.importa(nombre, contenido)
        with mock.patch.object(archivos, "MAX_PUNTOS", 20), self.assertRaises(archivos.NoSirve):
            self.importa("a.fit", hacer_fit())
        with mock.patch.object(archivos, "MAX_INDICE", 10), self.assertRaises(archivos.NoSirve):
            self.importa("a.zip", hacer_zip({"a.fit": hacer_fit()}))
        t = time.time()
        self.assertEqual(len(list(archivos._trozos_json(io.BytesIO(b"[" + b"1," * 10**6 + b"1]")))), 10**6 + 1)
        self.assertLess(time.time() - t, 15)

    def test_valores_raros_no_rompen_el_panel(self):
        dias = [{"calendarDate": "2026-01-01", "restingHeartRate": "abc", "totalSteps": 100},
                {"calendarDate": "2026-13-45", "totalSteps": 5}, {"calendarDate": "2026-01-02", "totalSteps": [1]}]
        self.importa("UDSFile_x.json", json.dumps(dias))
        d = self.dia("2026-01-01")
        self.assertEqual((d["reposo"], d["pasos"]), (None, 100))
        with bd.abrir() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM bienestar").fetchone()[0], 1)
        self.importa("a.gpx", GPX.replace("Vuelta de prueba", "x" * 5000))
        self.assertEqual(len(self.filas()[0]["nombre"]), 200)


class Subida(unittest.TestCase):
    O = {"origin": "http://localhost:8080"}
    B = {**O, "content-type": "application/octet-stream"}

    def setUp(self):
        limpia()
        bd.guardar("totp", None)
        acceso.poner_clave("una-clave-de-prueba-larga")
        self.c = TestClient(app.crear(), base_url="http://localhost:8080", follow_redirects=False)
        self.c.post("/acceso", json={"clave": "una-clave-de-prueba-larga"}, headers=self.O)

    def nueva(self, nombre, tam):
        return self.c.post("/api/importar/nueva", json={"nombre": nombre, "tam": tam}, headers=self.O)

    def lee(self, i, clave=None):
        self.assertEqual(self.c.post("/api/importar/empezar", json={"id": i, "clave": clave}, headers=self.O).status_code, 200)
        for _ in range(200):
            e = self.c.get("/api/importar").json()
            if e["fase"] != "leyendo":
                return e
            time.sleep(.05)
        self.fail("no termina")

    def test_subida_entera(self):
        b = hacer_zip({"a.fit": hacer_fit()}, "k")
        i = self.nueva("a.zip", len(b)).json()["id"]
        for pos in range(0, len(b), 500):
            r = self.c.post(f"/api/importar/trozo?id={i}&pos={pos}", content=b[pos:pos + 500], headers=self.B)
            self.assertEqual(r.status_code, 200)
        self.assertEqual(self.lee(i)["fase"], "clave")
        self.assertTrue(self.lee(i, "mala")["mala"])
        e = self.lee(i, "k")
        self.assertEqual((e["fase"], e["nuevas"], e["total"]), ("hecho", 1, 1))
        self.assertFalse(subida._fichero().exists())
        self.assertNotIn("clave", json.dumps(bd.leer("importacion")))

    def test_cancelar_borra_lo_subido(self):
        b = hacer_zip({"a.fit": hacer_fit()}, "k")
        i = self.nueva("a.zip", len(b)).json()["id"]
        self.c.post(f"/api/importar/trozo?id={i}&pos=0", content=b, headers=self.B)
        self.lee(i)
        self.assertTrue(subida._fichero().exists())
        self.c.post("/api/importar/cancelar", json={}, headers=self.O)
        self.assertFalse(subida._fichero().exists())
        self.assertEqual(self.c.get("/api/importar").json()["fase"], "nada")

    def test_lo_que_no_se_acepta(self):
        self.assertEqual(self.nueva("a.exe", 10).status_code, 400)
        self.assertEqual(self.nueva("a.zip", config.MAX_SUBIDA + 1).status_code, 400)
        self.assertEqual(self.nueva("a.zip", "10").status_code, 400)
        i = self.nueva("a.fit", 10).json()["id"]
        u = f"/api/importar/trozo?id={i}&pos=0"
        self.assertEqual(self.c.post(u, content=b"0" * 11, headers=self.B).status_code, 400)          # más de lo anunciado
        self.assertEqual(self.c.post(u.replace("pos=0", "pos=5"), content=b"0", headers=self.B).status_code, 400)
        self.assertEqual(self.c.post(u.replace(i, "otra"), content=b"0", headers=self.B).status_code, 400)
        self.assertEqual(self.c.post(u, content=b"0", headers={**self.B, "origin": "https://malo.example"}).status_code, 403)
        self.assertEqual(self.c.post("/api/importar/nueva", content=b"{}", headers=self.B).status_code, 403)
        self.assertEqual(self.c.post("/api/importar/empezar", json={"id": i}, headers=self.O).status_code, 400)   # incompleta


if __name__ == "__main__":
    unittest.main()
