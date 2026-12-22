"""Configuración común: hay que ponerla antes de que se cargue folgo."""
import os
import tempfile

os.environ.update(FOLGO_DATOS=tempfile.mkdtemp(prefix="folgo-prueba-"), FOLGO_URL="http://localhost:8080",
                  GITHUB_CLIENT_ID="x", GITHUB_CLIENT_SECRET="y", GITHUB_PERMITIDOS="42")
