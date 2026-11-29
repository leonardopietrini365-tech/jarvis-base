"""Indirizzo e richieste HTTP dei client locali di Jarvis."""
import base64
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from impostazioni import ORIGINE, PASSWORD, PORTA, env


def _origine(url):
    if any(ord(c) < 33 or ord(c) == 127 for c in url):
        raise ValueError("Indirizzo Jarvis non valido.")
    parti = urlsplit(url)
    if (parti.scheme not in ("http", "https") or not parti.hostname
            or parti.username is not None or "\\" in parti.netloc or parti.port == 0):
        raise ValueError("Usa un indirizzo HTTP o HTTPS di Jarvis senza credenziali.")
    return parti.scheme, parti.hostname, parti.port or (443 if parti.scheme == "https" else 80)


def indirizzo_server():
    """JARVIS_SERVER prevale sul file server_jarvis.txt e sull'indirizzo locale."""
    valore = env.get("JARVIS_SERVER", "").strip()
    if not valore:
        file_server = Path(__file__).with_name("server_jarvis.txt")
        try:
            valore = file_server.read_text(encoding="utf-8").splitlines()[0].strip()
        except (OSError, UnicodeError, IndexError):
            pass
    valore = valore or f"http://127.0.0.1:{PORTA}"
    if "://" not in valore:
        valore = "http://" + valore
    _origine(valore)
    parti = urlsplit(valore)
    if parti.path not in ("", "/") or parti.query or parti.fragment:
        raise ValueError("JARVIS_SERVER deve indicare l'origine del server senza percorso, query o frammento.")
    return valore.rstrip("/")


SERVER = indirizzo_server()
_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def _origin_autorizzata(url):
    schema, host, porta = _origine(url)
    origine = schema, host, porta
    if origine == _origine(SERVER) or (host in _LOOPBACK and porta == PORTA):
        return True
    return bool(ORIGINE and origine == _origine(ORIGINE))


def intestazioni_jarvis(url, extra=None):
    """Autentica Jarvis solo verso un'origine consentita e su HTTPS o loopback."""
    intestazioni = dict(extra or {})
    if PASSWORD and _origin_autorizzata(url):
        schema, host, _ = _origine(url)
        if schema != "https" and host not in _LOOPBACK:
            raise ValueError("Per collegare un client Jarvis da un altro computer usa HTTPS.")
        valore = base64.b64encode(f"jarvis:{PASSWORD}".encode()).decode("ascii")
        intestazioni["Authorization"] = "Basic " + valore
    return intestazioni


class _SenzaRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = build_opener(_SenzaRedirect())
_opener_locale = build_opener(ProxyHandler({}), _SenzaRedirect())


def richiesta_jarvis(percorso, dati=None, *, timeout=10, base=SERVER):
    if not percorso.startswith("/") or percorso.startswith("//"):
        raise ValueError("Indica un percorso del server Jarvis.")
    url = base.rstrip("/") + percorso
    if not _origin_autorizzata(url):
        raise ValueError("Questa origine non è configurata come server Jarvis.")
    schema, host, _ = _origine(url)
    locale = host in _LOOPBACK
    if not locale and schema != "https":
        raise ValueError("Per collegare un client Jarvis da un altro computer usa HTTPS.")
    corpo = json.dumps(dati).encode() if dati is not None else None
    intestazioni = intestazioni_jarvis(url, {"Content-Type": "application/json"} if corpo is not None else None)
    richiesta = Request(url, data=corpo, headers=intestazioni)
    return (_opener_locale if locale else _opener).open(richiesta, timeout=timeout)


def leggi_json_jarvis(percorso, dati=None, *, timeout=10, base=SERVER):
    limite = 1024 * 1024
    with richiesta_jarvis(percorso, dati, timeout=timeout, base=base) as risposta:
        contenuto = risposta.read(limite + 1)
    if len(contenuto) > limite:
        raise ValueError("La risposta di Jarvis supera il limite di lettura.")
    risultato = json.loads(contenuto)
    if not isinstance(risultato, dict):
        raise ValueError("Il server ha restituito una risposta Jarvis non valida.")
    return risultato
