"""Controlla se su GitHub c'è una versione più nuova."""
import json
import platform
import re
import ssl
import sys
import urllib.request

from . import NOME, __version__

DEPOSITO = "paolopapinutto-rgb/Audiolab---EngineToRekordbox"
PAGINA = f"https://github.com/{DEPOSITO}/releases/latest"


def _numeri(v):
    return tuple(int(x) for x in re.findall(r"\d+", v))


def pacchetto():
    if sys.platform == "win32":
        return f"{NOME}_Windows.zip"
    return f"{NOME}_Mac_{'AppleSilicon' if platform.machine() == 'arm64' else 'Intel'}.zip"


def scegli(release):
    """-> (versione, indirizzo da scaricare) se è più nuova di questa, altrimenti None."""
    versione = release["tag_name"].lstrip("v")
    if _numeri(versione) <= _numeri(__version__):
        return None
    for a in release.get("assets", []):
        url = a.get("browser_download_url", "")
        if a.get("name") == pacchetto() and url.startswith(f"https://github.com/{DEPOSITO}/"):
            return versione, url
    return versione, PAGINA


def cerca():
    import certifi      # nell'app compilata per Mac i certificati di sistema non si trovano
    r = urllib.request.Request(f"https://api.github.com/repos/{DEPOSITO}/releases/latest",
                               headers={"User-Agent": f"{NOME}/{__version__}"})
    try:
        with urllib.request.urlopen(r, timeout=15, context=ssl.create_default_context(
                cafile=certifi.where())) as f:
            return scegli(json.load(f))
    except (OSError, ValueError, KeyError) as e:
        raise RuntimeError("Non riesco a controllare gli aggiornamenti. "
                           f"Sei collegato a Internet?\n\n{e}") from e
