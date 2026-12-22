"""Configuración por variables de entorno. Ningún secreto tiene valor por defecto."""
import os
from pathlib import Path
from urllib.parse import urlsplit

DATOS = Path(os.environ.get("FOLGO_DATOS", "datos"))
URL = os.environ.get("FOLGO_URL", "http://localhost:8080").rstrip("/")
HOST = urlsplit(URL).hostname or "localhost"
SEGURO = URL.startswith("https://")
if not SEGURO and HOST not in ("localhost", "127.0.0.1"):
    raise SystemExit("FOLGO_URL tiene que ser https:// (http solo se admite en localhost).")

# Cabecera con la IP real que pone tu proxy (p. ej. CF-Connecting-IP). Vacía = IP de la conexión.
CABECERA_IP = os.environ.get("FOLGO_CABECERA_IP", "")
CADA = max(300, int(os.environ.get("FOLGO_CADA_SEG", "900")))
ZONA = os.environ.get("FOLGO_ZONA", "Europe/Madrid")
MAX_SUBIDA = int(os.environ.get("FOLGO_MAX_SUBIDA_MB", "1024")) * 2**20
DIAS_SESION = int(os.environ.get("FOLGO_DIAS_SESION", "14"))

GITHUB_ID = os.environ.get("GITHUB_CLIENT_ID", "")
GITHUB_SECRETO = os.environ.get("GITHUB_CLIENT_SECRET", "")
# Identificadores numéricos: el nombre de usuario de GitHub se puede cambiar y reutilizar; el número no.
GITHUB_PERMITIDOS = {x.strip() for x in os.environ.get("GITHUB_PERMITIDOS", "").split(",") if x.strip()}

STRAVA_ID = os.environ.get("STRAVA_CLIENT_ID", "")
STRAVA_SECRETO = os.environ.get("STRAVA_CLIENT_SECRET", "")
STRAVA_REFRESCO = os.environ.get("STRAVA_REFRESH_TOKEN", "")
INTERVALS_CLAVE = os.environ.get("INTERVALS_KEY", "")
INTERVALS_ATLETA = os.environ.get("INTERVALS_ATLETA", "0")
HEVY_CLAVE = os.environ.get("HEVY_KEY", "")
