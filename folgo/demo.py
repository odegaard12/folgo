"""Datos inventados para probar el panel. Ninguna cifra ni ruta es de nadie."""
import json
import math
import random
import shutil
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

from . import acceso, bd, config, unir
from .fuentes.archivos import codificar

CLAVE = "folgo-de-demostracion"
CENTRO = (40.4153, -3.6844)  # un parque público de Madrid


# las rutas de siempre, en km; la forma sale del nombre, así que se repite cada vez
RUTAS = {"Run": (5.2, 7.4, 10.1, 13.8, 17.5), "TrailRun": (8.6, 12.3, 16.4), "Ride": (24, 38, 52, 74), "Walk": (3.4, 5.1, 8.2)}


def _trazo(deporte, km, az):
    """Bucle irregular de unos `km` kilómetros que empieza y acaba en el parque."""
    fijo = random.Random(f"{deporte}-{km}")
    n, g = max(40, int(km * 14)), fijo.uniform(0, 6.28)
    f = [fijo.uniform(-.5, .5) / (k + 1) for k in range(7)]
    forma = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        q = 1 + sum(c * math.sin((k + 1) * t + g * (k + 1)) for k, c in enumerate(f)) * .8
        forma.append((q * math.sin(t + g), q * math.cos(t + g)))
    escala = km / 111 / sum(math.dist(a, b) for a, b in zip(forma, forma[1:]))
    y0, x0 = forma[0]
    return [(CENTRO[0] + (y - y0) * escala + az.gauss(0, 3e-5),
             CENTRO[1] + (x - x0) * escala / math.cos(math.radians(CENTRO[0])) + az.gauss(0, 4e-5)) for y, x in forma]


def _series(seg, km, pulso, pts, az):
    n = 400
    s = {k: [] for k in ("time", "distance", "heartrate", "altitude", "velocity_smooth", "latlng")}
    v = km * 1000 / seg
    for i in range(n):
        x = i / (n - 1)
        s["time"].append(round(seg * x))
        s["distance"].append(round(km * 1000 * x, 1))
        s["heartrate"].append(round(pulso - 26 * math.exp(-x * 14) + 9 * math.sin(x * 21) + 8 * x + az.uniform(-2, 2)))
        s["altitude"].append(round(640 + 14 * math.sin(x * 9) + 7 * math.sin(x * 23), 1))
        s["velocity_smooth"].append(round(v * (1 + .09 * math.sin(x * 17) + az.uniform(-.03, .03)), 2))
        s["latlng"].append(pts[min(len(pts) - 1, int(x * len(pts)))])
    return s


def _vatios(n, az):
    """Una salida con medidor: llano, algún repecho y un rato fuerte en medio."""
    return [max(0, round(150 + 34 * math.sin(i / n * 29) + (38 if .4 < i / n < .62 else 0) + az.gauss(0, 14))) for i in range(n)]


def _plan(hoy):
    """Diez semanas hasta la media: la segunda en marcha, para que se vea lo hecho, lo de hoy y lo que falta."""
    ini = hoy - timedelta(days=hoy.weekday() + 14)
    cal, fin = [600, 45, 65, 85, "Calienta sin prisa"], [420, 60, 45, 85, "Suelta las piernas"]
    s = []
    for w in range(10):
        n, p = 3 + w % 4, 88 + w // 3 * 3
        umbral = [cal, *[q for i in range(n) for q in ([480, p, p, 90, f"Bloque {i + 1} de {n}"], [240, 55, 55, 85, ""])], fin]
        for k, f, nombre, m, x, t in (
                (0, "fuerza", "Gimnasio", 50, "Sentadilla, peso muerto, remo y press: cuatro series de ocho.", None),
                (1, "bici", f"Umbral {n} × 8 min", sum(q[0] for q in umbral) // 60, "Fuerte pero controlado. En el último bloque deberías poder con uno más.", umbral),
                (2, "correr", "Rodaje suave", 45, "A ritmo de hablar.", None),
                (4, "correr", "Series 6 × 800 m", 55, "Con dos minutos de trote entre una y otra.", None),
                (6, "correr", "Tirada larga", 70 + 6 * w, "Sin mirar el reloj. Los últimos diez minutos, algo más alegres.", None)):
            s.append({"d": (ini + timedelta(days=7 * w + k)).isoformat(), "f": f, "n": nombre, "m": m, "x": x, **({"p": t} if t else {})})
    return {"n": "Diez semanas para la media", "s": s,
            "b": [{"d": ini.isoformat(), "n": "Base", "x": "Coger el hábito y sumar kilómetros suaves."},
                  {"d": (ini + timedelta(days=28)).isoformat(), "n": "Construir", "x": "Sube la intensidad y la tirada se alarga."},
                  {"d": (ini + timedelta(days=56)).isoformat(), "n": "Afinar", "x": "Menos volumen y piernas frescas."}],
            "r": [{"t": "Un día perdido", "x": "No se recupera: sigue con lo que toca."}, {"t": "Si algo duele", "x": "Para y descansa. El plan espera."}]}


def preparar():
    az = random.Random(7)
    config.DATOS = Path(tempfile.mkdtemp(prefix="folgo-demo-"))
    bd.preparar()
    acceso.poner_clave(CLAVE)
    hoy, dias, filas, detalles, fuerza, bien = date.today(), 720, [], [], [], []
    fondo = fatiga = 20.0
    ayer = []
    num = 1000
    for k in range(dias, -1, -1):
        d = hoy - timedelta(days=k)
        prog = 1 - k / dias
        planes = {0: ["Pilates"], 1: ["Run"], 2: ["Padel"], 3: ["WeightTraining"], 4: ["Padel"],
                  5: ["Ride"] if d.isocalendar().week % 2 else ["TrailRun"], 6: ["Run"] if az.random() < .6 else ["Walk"]}
        hechos = [s for s in planes[d.weekday()] if az.random() < .5 + .32 * prog]
        carga_dia = 0
        for s in hechos:
            num += 1
            ruta = az.choice(RUTAS[s][:max(2, round(len(RUTAS[s]) * (.4 + .7 * prog)))]) if s in RUTAS else None
            km = ruta and ruta * az.uniform(.99, 1.01)
            ritmo = {"Run": 345 - 45 * prog, "TrailRun": 430 - 30 * prog, "Ride": 165, "Walk": 660}.get(s)
            seg = int(km * ritmo * az.uniform(.95, 1.06)) if km else int(az.uniform(45, 100) * 60)
            pulso = {"Run": 156, "TrailRun": 151, "Ride": 134, "Walk": 101, "Padel": 131, "WeightTraining": 112,
                     "Pilates": 88}[s] + az.randint(-7, 7) - round(5 * prog)
            ini = datetime(d.year, d.month, d.day, az.choice([9, 10, 18, 19, 20]), az.randint(0, 59))
            if ini > datetime.now():
                continue
            pts = _trazo(s, ruta, az) if km else None
            carga = round(seg / 3600 * ((pulso - 50) / 105) ** 2 * 100)
            carga_dia += carga
            nombre = {"Run": ["Rodaje suave", "Series en el parque", "Tirada larga"], "TrailRun": ["Caminos con amigos"],
                      "Ride": ["Vuelta en bici", "Bici con café"], "Walk": ["Paseo"], "Padel": ["Partido de pádel"],
                      "WeightTraining": ["Tren superior", "Pierna"], "Pilates": ["Pilates"]}[s]
            base = {"inicio": ini.isoformat(), "deporte": s, "nombre": az.choice(nombre), "seg": seg, "total": seg + 180,
                    "km": km and round(km, 2), "desnivel": km and round(km * {"TrailRun": 34, "Ride": 11}.get(s, 5)),
                    "kcal": round(seg / 60 * pulso / 15), "pulso": pulso, "pulso_max": pulso + az.randint(18, 32)}
            filas.append({**base, "fuente": "strava", "id": str(num), "traza": pts and codificar(pts), "aparato": "Reloj A",
                          "equipo": {"Run": "g1" if k > 330 else "g2" if num % 3 else "g3", "TrailRun": "g4", "Ride": "b1", "Padel": "g5"}.get(s)})
            if az.random() < .8:  # el mismo entreno visto por la otra fuente, a veces con la distancia mal
                mal = 1.24 if km and az.random() < .025 else az.uniform(.99, 1.01)
                filas.append({**base, "fuente": "intervals", "id": f"i{num}", "carga": carga, "nombre": "Actividad",
                              "inicio": (ini + timedelta(seconds=az.randint(-40, 40))).isoformat(),
                              "deporte": s if km else "Workout", "km": km and round(km * mal, 2), "aparato": "Reloj B"})
            if km:
                p = seg / km
                esf = [[n, m, round(m / 1000 * p * f)] for n, m, f in (
                    ("1K", 1000, .88), ("5K", 5000, .95), ("10K", 10000, .98), ("15K", 15000, .99)) if m <= km * 1000]
                parc = [[1000, round(p * az.uniform(.94, 1.06)), pulso + az.randint(-6, 8), az.randint(-9, 9)] for _ in range(int(km))]
                detalles.append((str(num), json.dumps({"esfuerzos": esf, "parciales": parc}),
                                 json.dumps(_series(seg, km, pulso, pts, az) | ({"watts": _vatios(400, random.Random(num))} if s == "Ride" else {})) if k < 60 else None))
            else:
                detalles.append((str(num), json.dumps({"esfuerzos": [], "parciales": []}), None))
            if s == "WeightTraining":
                for e, w in (("Press banca", 42), ("Sentadilla", 58), ("Peso muerto", 70), ("Remo", 38), ("Press militar", 26)):
                    if az.random() < .75:
                        peso = 2.5 * round((w * (1 + .45 * prog) + az.uniform(-3, 3)) / 2.5)
                        fuerza.append((str(num), d.isoformat(), e, peso, 8, peso * 8 * 4, 0, json.dumps([[peso, 8, 0]] * 4)))
        fondo += (carga_dia - fondo) / 42
        fatiga += (carga_dia - fatiga) / 7
        t = int((az.gauss(7.3, .7) - (.4 if "Padel" in ayer else 0)) * 3600)
        extra, ayer = (3 if not ayer else -4 if "Padel" in ayer else 0), hechos
        bien.append((d.isoformat(), t, int(t * .56), int(t * .2), int(t * .24), round(56 - 6 * prog + az.uniform(-2, 2) + fatiga / 30),
                     round(52 + 14 * prog + az.gauss(0, 6) - fatiga / 12 + extra), int(az.uniform(4500, 14000)),
                     round(78 - 3.5 * prog + az.uniform(-.4, .4), 1) if d.weekday() == 0 else None, round(fondo, 1), round(fatiga, 1)))
    carreras = [f for f in filas if f["deporte"] in ("Run", "TrailRun") and f["fuente"] == "strava"][8::13]
    for n, f in enumerate(carreras):
        f.update(prueba=1, total=f["seg"], nombre=f"{('Carrera popular del Parque', 'Vuelta al Barrio', 'Nocturna de Verano')[n % 3]}, {f['km']:.0f} km" if f["deporte"] == "Run" else "Trail de la Sierra")
    bd.guardar_origen(filas)
    with bd.abrir() as c:
        c.executemany("INSERT INTO detalle(fuente,id,resumen,series) VALUES('strava',?,?,?)", detalles)
        c.executemany("INSERT INTO bienestar VALUES(?,?,?,?,?,?,?,?,?,?,?)", bien)
        c.executemany("INSERT OR REPLACE INTO fuerza VALUES(?,?,?,?,?,?,?,?)", fuerza)
    ya = int(datetime.now().timestamp())
    bd.guardar("estado", {k: {"bien": ya, "error": None} for k in ("strava", "intervals", "hevy")})
    bd.guardar("cita", {"nombre": "Media maratón de primavera", "fecha": (hoy + timedelta(days=52)).isoformat(), "km": 21.1, "f": "correr"})
    bd.guardar("plan", _plan(hoy))
    bd.guardar("ftp", 210)
    bd.guardar("ftps", [["", 195], [(hoy - timedelta(days=110)).isoformat(), 203], [(hoy - timedelta(days=33)).isoformat(), 210]])
    bd.guardar("metas", {"ano": 300})
    bd.guardar("molestia", {"n": "Rodilla derecha", "d": {(hoy - timedelta(days=k)).isoformat(): max(0, min(10, round(1 + k / 9 + az.uniform(-1, 1)))) for k in range(1, 40) if k % 6}})
    bd.guardar("habitos", [{"n": "Movilidad de cadera", "x": "Diez minutos antes de cenar.", "d": sorted((hoy - timedelta(days=k)).isoformat() for k in range(1, 30) if k % 5)}])
    bd.guardar("equipo", {"g1": ["Azules de rodar", 741.3, True], "g2": ["Verdes de rodar", 512.6, False], "g3": ["Las rápidas", 236.1, False],
                          "g4": ["De monte", 388.4, False], "g5": ["De pádel", 0, False], "b1": ["Bici de carretera", 1413.2, False]})
    with bd.abrir() as c:
        for s, w in (("Padel", {"animo": 4, "nota": "El mejor partido en semanas. La derecha entraba sola."}),
                     ("Run", {"animo": 3, "nota": "Piernas algo pesadas al principio; desde el km 4, muy bien."}), ("WeightTraining", {"animo": 2})):
            i = max((f for f in filas if f["deporte"] == s and f["fuente"] == "strava"), key=lambda f: f["inicio"])["id"]
            c.execute("INSERT INTO correccion VALUES('strava',?,?)", (i, json.dumps(w, ensure_ascii=False)))
    bd.guardar("demo", True)
    unir.recalcular()
    print(f"\n  Demostración en {config.URL}  ·  contraseña: {CLAVE}\n", flush=True)


SIN_SERVIDOR = """globalThis.FOLGO_HOY = '%s';
{ // demostración sin servidor: las respuestas salen de ficheros y no se guarda nada
  const de = globalThis.fetch.bind(globalThis), J = (d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { 'content-type': 'application/json' } }); let fichas;
  globalThis.fetch = async (u, o) => {
    if (typeof u !== 'string' || !u.startsWith('/')) return de(u, o);
    if (o?.method === 'POST') return J({ error: 'Esto es una demostración: aquí no se guarda nada.' }, 403);
    if (u.startsWith('/api/actividad/')) { fichas ||= de('api/fichas.json').then(r => r.json()); return J((await fichas)[decodeURIComponent(u.slice(15))] ?? null) }
    const fijo = { '/api/ocultas': [], '/api/seguridad': { copias: [], sesiones: [], codigo: true, clave: true }, '/api/importar': { fase: 'nada' } }[u];
    return fijo ? J(fijo) : de(u.slice(1) + '.json');
  };
}
"""


def pagina(d, marca, guion):
    """El panel como página estática: rutas relativas y un guion que hace de servidor."""
    shutil.copytree(Path(__file__).parent / "web", d, dirs_exist_ok=True, ignore=shutil.ignore_patterns("acceso.*", "sw.js", "*.webmanifest"))
    h = (d / "index.html").read_text("utf-8")
    manifiesto = '<link rel="manifest" href="folgo.webmanifest">' if marca == "navegador" else ""
    for a, b in (('<html lang="es">', f'<html lang="es" data-{marca}>'), ('<link rel="preload" href="/api/datos" as="fetch" crossorigin>', ""),
                 ('<link rel="manifest" href="/manifiesto.webmanifest" crossorigin="use-credentials">', manifiesto),
                 ('<script src="/js/tema.js">', f'<script src="{guion}"></script><script src="/js/tema.js">'),
                 ('"/', '"')):
        assert a in h, a
        h = h.replace(a, b)
    (d / "index.html").write_text(h, "utf-8")


def web(ruta):
    """La demostración como página estática, para publicarla sin servidor."""
    from . import datos
    preparar()
    d = Path(ruta)
    pagina(d, "demo", "demo.js")
    (d / "api").mkdir(exist_ok=True)
    escribe = lambda n, x: (d / "api" / f"{n}.json").write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")), "utf-8")
    t = datos.todo()
    escribe("datos", {**t, "conexiones": {k: "servidor" for k in t["estado"]}, "trabajando": False})
    escribe("rutas", datos.rutas())
    escribe("repetidas", datos.repetidas())
    escribe("fichas", {a["id"]: datos.detalle(a["id"]) for a in t["acts"]})
    (d / "demo.js").write_text(SIN_SERVIDOR % datetime.now().isoformat(timespec="seconds"), "utf-8")
