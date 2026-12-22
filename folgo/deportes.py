"""Familias de deporte y reglas de nombre."""
import re
import unicodedata

FAMILIA = {
    "Run": "correr", "TrailRun": "correr", "VirtualRun": "correr",
    "Walk": "caminar", "Hike": "caminar",
    "Ride": "bici", "GravelRide": "bici", "MountainBikeRide": "bici", "EBikeRide": "bici", "VirtualRide": "bici",
    "Padel": "raqueta", "Tennis": "raqueta", "Squash": "raqueta", "Badminton": "raqueta", "Pickleball": "raqueta",
    "WeightTraining": "fuerza", "Crossfit": "fuerza", "HighIntensityIntervalTraining": "fuerza", "Core": "fuerza",
    "Clase": "fuerza",
    "Swim": "agua", "Canoeing": "agua", "Kayaking": "agua", "Rowing": "agua", "StandUpPaddling": "agua", "Surfing": "agua",
    "Pilates": "suave", "Yoga": "suave",
}
CON_DISTANCIA = {"correr", "caminar", "bici", "agua"}
SIN_DISTANCIA = {"raqueta", "fuerza", "suave"}   # la del reloj en una pista o en el gimnasio no significa nada
GENERICO = {"Workout", "Other", ""}


def familia(deporte):
    return FAMILIA.get(deporte, "otros")


def compatibles(a, b):
    fa, fb = familia(a), familia(b)
    if a in GENERICO or b in GENERICO:
        # un reloj sin modo propio graba "Workout": puede ser pádel o fuerza, pero no una salida con distancia
        return not ({fa, fb} & CON_DISTANCIA)
    return fa == fb


def simple(t):
    return unicodedata.normalize("NFD", (t or "").lower()).encode("ascii", "ignore").decode()


def aplicar_reglas(deporte, nombre, dia, reglas):
    """Primera regla que encaja: {"si": regex del nombre, "de": [deportes], "a": deporte, "desde"/"hasta": día}."""
    t = simple(nombre)
    for r in reglas or []:
        if r.get("de") and deporte not in r["de"]:
            continue
        if (r.get("desde") and dia < r["desde"]) or (r.get("hasta") and dia > r["hasta"]):
            continue
        if re.search(r.get("si", ""), t):
            return r["a"]
    return deporte
