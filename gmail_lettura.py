"""Accesso a Gmail con il solo scope ufficiale gmail.readonly."""

import base64
import hashlib
import json
import os
import re
import secrets
import stat
import tempfile
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
CONSENSO = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
REVOCA = "https://oauth2.googleapis.com/revoke"
GMAIL = "https://gmail.googleapis.com/gmail/v1/users/me"
FILE_TOKEN = Path.home() / ".config" / "jarvis-base" / "gmail.json"


class _SoloDestinazione(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_HTTPS = build_opener(_SoloDestinazione())


def _richiedi(url, *, modulo=None, accesso=None, leggi_json=True):
    headers = {"Accept": "application/json"}
    if accesso:
        headers["Authorization"] = "Bearer " + accesso
    dati = None
    if modulo is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
        dati = urlencode(modulo).encode()
    try:
        with _HTTPS.open(Request(url, dati, headers), timeout=25) as risposta:
            if not leggi_json:
                return None
            limite = 1024 * 1024
            contenuto = risposta.read(limite + 1)
            dati = json.loads(contenuto) if len(contenuto) <= limite else None
            if not isinstance(dati, dict):
                raise ValueError
            return dati
    except HTTPError as errore:
        raise RuntimeError(f"Google ha rifiutato la richiesta Gmail (HTTP {errore.code}).") from None
    except (URLError, OSError, ValueError):
        raise RuntimeError("Il servizio Gmail non ha risposto correttamente.") from None


def _client(config):
    client_id = config.get("GMAIL_CLIENT_ID", "").strip()
    client_secret = config.get("GMAIL_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Configura il client OAuth Desktop Google in GMAIL_CLIENT_ID e GMAIL_CLIENT_SECRET.")
    return {"client_id": client_id, "client_secret": client_secret}


def _scope_corrisponde(valore):
    return isinstance(valore, str) and set(valore.split()) == {SCOPE}


def _salva_token(contenuto, file_token):
    file_token.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, percorso = tempfile.mkstemp(prefix=".gmail-", dir=file_token.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as archivio:
            json.dump(contenuto, archivio)
        os.replace(percorso, file_token)
    finally:
        Path(percorso).unlink(missing_ok=True)


def _leggi_token(file_token):
    try:
        with file_token.open(encoding="utf-8") as archivio:
            if os.name == "posix" and stat.S_IMODE(os.fstat(archivio.fileno()).st_mode) & 0o077:
                raise RuntimeError("Imposta i permessi del file Gmail a 600 prima di proseguire.")
            valore = json.load(archivio)
    except FileNotFoundError:
        raise RuntimeError("Collega Gmail con python gmail_lettura.py collega.") from None
    except (OSError, ValueError):
        raise RuntimeError("Il file locale dell’autorizzazione Gmail non è leggibile.") from None
    if not (isinstance(valore, dict) and _scope_corrisponde(valore.get("scope"))
            and isinstance(valore.get("refresh_token"), str) and valore["refresh_token"]):
        raise RuntimeError("Il permesso Gmail salvato è incompleto. Collega di nuovo Gmail in sola lettura.")
    return valore


def gmail_configurata(config, file_token=FILE_TOKEN):
    """Verifica solo il consenso locale, senza contattare Google."""
    try:
        return _leggi_token(file_token).get("client_id") == _client(config)["client_id"]
    except RuntimeError:
        return False


def collega(config, file_token=FILE_TOKEN):
    client = _client(config)
    stato = secrets.token_urlsafe(32)
    verifica = secrets.token_urlsafe(64)
    sfida = base64.urlsafe_b64encode(hashlib.sha256(verifica.encode()).digest()).decode().rstrip("=")
    esito = None

    class Callback(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(5)

        def do_GET(self):
            nonlocal esito
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            stato_ricevuto = query.get("state", [""])
            valido = (url.path == "/oauth" and self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
                      and len(stato_ricevuto) == 1 and secrets.compare_digest(stato_ricevuto[0].encode(), stato.encode()))
            if valido:
                codice = query.get("code", [])
                esito = codice[0] if len(codice) == 1 and "error" not in query else ""
            messaggio = ("Torna alla finestra di Jarvis per verificare il collegamento Gmail." if valido
                         else "Richiesta di collegamento Gmail non valida.")
            self.send_response(200 if valido else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(messaggio.encode())

        def log_message(self, *args):
            pass  # L’URL di ritorno contiene un codice di autorizzazione monouso.

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.timeout = 1
        ritorno = f"http://127.0.0.1:{server.server_port}/oauth"
        url = CONSENSO + "?" + urlencode({"client_id": client["client_id"], "redirect_uri": ritorno,
                                          "response_type": "code", "scope": SCOPE, "access_type": "offline",
                                          "prompt": "consent", "state": stato, "code_challenge": sfida,
                                          "code_challenge_method": "S256"})
        if not webbrowser.open(url):
            print("Apri nel browser di questo computer l’indirizzo di consenso Google:", url, flush=True)
        scadenza = time.monotonic() + 180
        while esito is None and time.monotonic() < scadenza:
            server.handle_request()
    if not esito:
        raise RuntimeError("Il consenso Google è scaduto o è stato annullato.")
    dati = _richiedi(TOKEN, modulo={**client, "code": esito, "redirect_uri": ritorno, "code_verifier": verifica,
                                    "grant_type": "authorization_code"})
    if not _scope_corrisponde(dati.get("scope")) or str(dati.get("token_type")).lower() != "bearer":
        raise RuntimeError("Google non ha confermato il solo permesso gmail.readonly. Il collegamento non è stato salvato.")
    if not isinstance(dati.get("refresh_token"), str) or not dati["refresh_token"]:
        raise RuntimeError("Google non ha fornito il permesso per rinnovare l’accesso.")
    _salva_token({"scope": SCOPE, "client_id": client["client_id"], "refresh_token": dati["refresh_token"]}, file_token)


def scollega(file_token=FILE_TOKEN):
    credenziali = _leggi_token(file_token)
    _richiedi(REVOCA, modulo={"token": credenziali["refresh_token"]}, leggi_json=False)
    file_token.unlink(missing_ok=True)


class Gmail:
    def __init__(self, config, file_token=FILE_TOKEN):
        client = _client(config)
        credenziali = _leggi_token(file_token)
        if credenziali.get("client_id") != client["client_id"]:
            raise RuntimeError("Il client Google è cambiato. Collega di nuovo Gmail.")
        dati = _richiedi(TOKEN, modulo={**client, "refresh_token": credenziali["refresh_token"], "grant_type": "refresh_token"})
        if ("scope" in dati and not _scope_corrisponde(dati["scope"])) or str(dati.get("token_type")).lower() != "bearer":
            raise RuntimeError("Il rinnovo Gmail non ha mantenuto il permesso di sola lettura.")
        self._accesso = dati.get("access_token")
        if not isinstance(self._accesso, str) or not self._accesso or any(car.isspace() for car in self._accesso):
            raise RuntimeError("Google non ha restituito un accesso Gmail valido.")
        self._esclusi = [voce.strip() for voce in config.get("EMAIL_ESCLUDI", "").split(",")
                         if re.fullmatch(r"[A-Za-z0-9._+@-]{1,254}", voce.strip())]
        self.account = hashlib.sha256(credenziali["refresh_token"].encode()).hexdigest()

    def elenco(self, massimo=10, giorni=3, *, importanti=False):
        ricerca = " ".join([f"newer_than:{min(30, max(1, int(giorni)))}d", *(f"-from:{voce}" for voce in self._esclusi)])
        labels = ["INBOX", "IMPORTANT"] if importanti else ["INBOX"]
        parametri = urlencode({"q": ricerca, "maxResults": min(50, max(1, int(massimo))),
                                "labelIds": labels, "fields": "messages/id"}, doseq=True)
        dati = _richiedi(GMAIL + "/messages?" + parametri, accesso=self._accesso)
        messaggi = dati.get("messages", [])
        if not isinstance(messaggi, list):
            raise RuntimeError("Gmail non ha restituito un elenco di messaggi valido.")
        return [m["id"] for m in messaggi
                if isinstance(m, dict) and isinstance(m.get("id"), str) and re.fullmatch(r"[A-Za-z0-9_-]{1,100}", m["id"])]

    def anteprima(self, messaggio):
        if not isinstance(messaggio, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", messaggio):
            raise ValueError("Identificativo Gmail non valido.")
        parametri = urlencode({"format": "full", "fields": "snippet,payload(headers(name,value))"})
        dati = _richiedi(f"{GMAIL}/messages/{messaggio}?{parametri}", accesso=self._accesso)
        payload = dati.get("payload", {})
        intestazioni = payload.get("headers", []) if isinstance(payload, dict) else []
        headers = {h["name"].lower(): h["value"] for h in intestazioni if isinstance(h, dict)
                   and isinstance(h.get("name"), str) and isinstance(h.get("value"), str)} if isinstance(intestazioni, list) else {}
        anteprima = dati.get("snippet", "")
        return {"da": " ".join(headers.get("from", "").split())[:160],
                "oggetto": " ".join(headers.get("subject", "").split())[:180],
                "testo": " ".join(anteprima.split())[:360] if isinstance(anteprima, str) else ""}


if __name__ == "__main__":
    import argparse
    from impostazioni import env

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("azione", choices=["collega", "scollega"])
    try:
        if parser.parse_args().azione == "collega":
            collega(env)
            print("Gmail collegato in sola lettura.")
        else:
            scollega()
            print("Accesso Gmail revocato.")
    except RuntimeError as errore:
        parser.exit(1, f"{errore}\n")
