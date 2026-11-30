"""Indirizzo locale e trasporto autenticato per Vosk e HUD."""
import urllib.request
from urllib.parse import urlsplit
from impostazioni import PORTA
from local_auth import token
from local_ai import NoRedirect

SERVER = f"http://127.0.0.1:{PORTA}"
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def local_urlopen(request, *args, **kwargs):
    if isinstance(request, str):
        request = urllib.request.Request(request)
    parsed = urlsplit(request.full_url)
    if parsed.scheme != "http" or parsed.netloc != f"127.0.0.1:{PORTA}":
        raise RuntimeError("Connessione esterna non autorizzata")
    request.add_header("X-Jarvis-Token", token())
    return _opener.open(request, *args, **kwargs)
