"""Cliente HTTP mínimo que comparten las fuentes."""
import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from .. import __version__


class SinPermiso(Exception):
    """La fuente rechaza las credenciales."""


class Limite(Exception):
    """La fuente pide esperar."""


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # una redirección se llevaría la cabecera de autorización a otro sitio
        return None


_abridor = urllib.request.build_opener(_SinRedireccion)


def pedir(url, parametros=None, cabeceras=None, datos=None, manda=None):
    """«datos» va como formulario. «manda» es (método, objeto) y va en JSON."""
    if parametros:
        url += "?" + urllib.parse.urlencode(parametros)
    cuerpo = urllib.parse.urlencode(datos).encode() if datos is not None else None
    tipo = {}
    if manda:
        cuerpo, tipo = json.dumps(manda[1]).encode(), {"Content-Type": "application/json"}
    r = urllib.request.Request(url, cuerpo, {"User-Agent": f"folgo/{__version__}", "Accept": "application/json",
                                             **tipo, **(cabeceras or {})}, method=manda[0] if manda else None)
    try:
        with _abridor.open(r, timeout=45) as h:
            t = h.read()
            return json.loads(t) if t.strip() else None, h.headers
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise SinPermiso(f"{e.code}") from None
        if e.code == 429:
            raise Limite("429") from None
        raise RuntimeError(f"HTTP {e.code}") from None


def utc(texto):
    """«2026-12-24T10:00:00Z» en segundos. None si no viene o no se entiende."""
    try:
        return int(datetime.fromisoformat(texto).timestamp())
    except (TypeError, ValueError):
        return None


def reducir(s, tope=1200):
    """Una serie de miles de puntos no se ve mejor en pantalla."""
    n = max((len(v) for v in s.values()), default=0)
    paso = max(1, -(-n // tope))
    return {k: [media(v[i:i + paso]) for i in range(0, n, paso)] if k == "watts" and paso > 1 else v[::paso] for k, v in s.items() if len(v) == n}


def media(v):
    """Los vatios saltan mucho de un segundo a otro: quedarse con uno de cada cuatro falsearía el mejor minuto."""
    v = [x for x in v if x is not None]
    return round(sum(v) / len(v)) if v else None
