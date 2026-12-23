"""La versión de navegador, sin navegador: el mismo Python contestando como lo haría en la pestaña."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

# En otro proceso: arrancar() cambia la configuración y las fuentes de todo el paquete.
GUION = r'''
import io, json, sys, zipfile
from pathlib import Path
from folgo import navegador
d = Path(sys.argv[1]); casa = d / "casa"; casa.mkdir()
def pide(orden, **c):
    codigo, r = navegador.responder(orden, json.dumps(c)); return codigo, json.loads(r)
navegador.arrancar(casa, "Zona/Inventada")
navegador.arrancar(casa, "Europe/Madrid")
sale = {"vacio": len(pide("GET /api/datos")[1]["acts"])}
P = "".join(f'<trkpt lat="{40 + i * .0003}" lon="-3"><ele>600</ele><time>2026-01-03T10:{i // 6:02}:{i % 6 * 10:02}Z</time></trkpt>' for i in range(120))
(d / "a.gpx").write_text(f'<?xml version="1.0"?><gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><type>running</type><trkseg>{P}</trkseg></trk></gpx>')
sale["importa"] = json.loads(navegador.importar(d / "a.gpx", "a.gpx", "", lambda n: None))["fase"]
t = pide("GET /api/datos")[1]
sale["una"], sale["marca"] = len(t["acts"]), t["navegador"]
sale["ficha"] = pide("GET /api/actividad/" + t["acts"][0]["id"])[0]
sale["ajustes"] = pide("POST /api/ajustes", metas={"horas": 9})[0], pide("POST /api/ajustes", metas={"horas": 99999})[0]
sale["strava"], sale["nada"] = pide("POST /api/conectar", fuente="strava", valores={})[0], pide("GET /api/nada")[0]
sale["zip"] = zipfile.is_zipfile(navegador.zip_con_todo())
copia = d / "copia.db"; copia.write_bytes(Path(navegador.copia()).read_bytes())
pide("POST /api/borrar", que="todo"); sale["borrado"] = len(pide("GET /api/datos")[1]["acts"])
(d / "falsa.db").write_bytes(b"esto no es una base" * 99)
import sqlite3
c = sqlite3.connect(copia); c.execute("VACUUM INTO ?", (str(d / "trampa.db"),)); c.close()
c = sqlite3.connect(d / "trampa.db"); c.execute("DROP TABLE origen"); c.execute("CREATE TABLE origen(otra)"); c.execute("INSERT INTO origen VALUES('x')"); c.commit(); c.close()
sale["malas"] = [bool(navegador.recuperar(d / n)) for n in ("falsa.db", "trampa.db")]
sale["sigue"] = len(pide("GET /api/datos")[1]["acts"])
from folgo import bd
c = sqlite3.connect(copia); c.executemany("INSERT OR REPLACE INTO ajuste VALUES(?,?)", [("clave", '"x"'), ("strava_refresco", '"x"'), ("claves", '{"strava": {"id": "1", "secreto": "x"}, "hevy": {"clave": "x"}}')]); c.commit(); c.close()
c = sqlite3.connect(copia); c.execute("CREATE TRIGGER x AFTER INSERT ON ajuste BEGIN DELETE FROM ajuste; END"); c.execute("CREATE TABLE extra(a)"); c.commit(); c.close()
sale["bien"] = navegador.recuperar(copia); sale["dentro"] = [r[0] for r in sqlite3.connect(casa / "folgo.db").execute("SELECT name FROM sqlite_master WHERE type='trigger' OR name='extra'")]; sale["de_servidor"] = [bd.leer("clave"), bd.leer("strava_refresco"), list(bd.leer("claves"))]; sale["vuelve"] = len(pide("GET /api/datos")[1]["acts"])
sale["sobra"] = sorted(p.name for p in casa.glob("nueva*"))
print(json.dumps(sale))
'''


class Navegador(unittest.TestCase):
    def test_lo_mismo_que_el_servidor_pero_en_la_pestana(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
            r = subprocess.run([sys.executable, "-c", GUION, d], capture_output=True, text=True, timeout=90,
                               cwd=Path(__file__).parents[1], env={**os.environ, "FOLGO_DATOS": d})
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            self.assertEqual(json.loads(r.stdout), {
                "vacio": 0, "importa": "hecho", "una": 1, "marca": True, "ficha": 200, "ajustes": [200, 400], "strava": 400,
                "nada": 404, "zip": True, "borrado": 0, "malas": [True, True], "sigue": 0, "bien": None, "vuelve": 1,
                "dentro": [], "de_servidor": [None, None, ["hevy"]], "sobra": []})

    def test_una_pieza_cambiada_no_se_publica(self):
        from folgo import navegador
        with tempfile.TemporaryDirectory() as d:
            for u in navegador.PIEZAS:
                (Path(d) / u.rsplit("/", 1)[1]).write_bytes(b"otra cosa")
            with self.assertRaises(SystemExit):
                navegador.web(Path(d) / "web", d)
            with zipfile.ZipFile(Path(d) / "web" / "folgo.zip") as z:      # dentro, solo código: ni servidor ni datos
                self.assertTrue({"folgo/__init__.py", "folgo/navegador.py", "folgo/fuentes/fit.py"} <= set(z.namelist()))
                self.assertFalse([n for n in z.namelist() if not n.endswith(".py") or n == "folgo/app.py"])


if __name__ == "__main__":
    unittest.main()


def test_compartir_llega_a_quien_lo_recibe():
    """El teléfono manda el archivo a donde diga el manifiesto: tiene que ser justo lo que atiende sw.js."""
    raiz = Path(__file__).parents[1] / "folgo"
    for manifiesto, sw, ruta, atiende in (("web/manifiesto.webmanifest", "web/sw.js", "/compartir", "u.pathname === '/compartir'"),
                                          ("web_navegador/folgo.webmanifest", "web_navegador/sw.js", "./compartir", "aqui.href + 'compartir'")):
        m, codigo = json.loads((raiz / manifiesto).read_text("utf-8")), (raiz / sw).read_text("utf-8")
        assert m["share_target"]["action"] == ruta and atiende in codigo
        assert f"getAll('{m['share_target']['params']['files'][0]['name']}')" in codigo
        for s in m.get("screenshots", []):
            assert (raiz.parent / "docs" / s["src"].removeprefix("../")).exists()
