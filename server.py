"""API locale di Jarvis. Nessun servizio esterno viene attivato automaticamente."""
import io
import json
import re
import secrets
import threading
import time
import urllib.parse
import wave
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from impostazioni import CARTELLA, HOST, PORTA, OFFLINE, PROFILO, env, nome_utente, titolo
from local_ai import Core, Session, OllamaProvider, CloudProvider
from local_memory import MarkdownMemory
from local_auth import token, valid

memory = MarkdownMemory()
core = Core(OllamaProvider(env) if OFFLINE else CloudProvider(env), memory, OFFLINE)
sessions = {}
session_guard = threading.Lock()
native = Session()
native.command = {"id": 0, "azione": ""}
native.note = {"id": 0, "titolo": "", "testo": ""}
native.window_mode = "auto"
native.voice = True
native.until = 0.0


def _new_session():
    with session_guard:
        if len(sessions) >= 128:
            return None
        sid = secrets.token_urlsafe(32)
        s = Session()
        sessions[sid] = s
        return sid


def dividi(testo):
    frasi = re.split(r"(?<=[.!?…])\s+", testo.strip())
    primo, i = frasi[0], 1
    while i < len(frasi) and len(primo) + len(frasi[i]) < 140:
        primo += " " + frasi[i]
        i += 1
    resto = " ".join(frasi[i:]).strip()
    return [primo] + ([resto] if resto else [])


def sintesi(testo):
    # Lazy import: chat works even if optional audio dependencies are absent.
    import voce_locale
    pcm = voce_locale.pcm_locale(testo)
    if not pcm:
        raise RuntimeError("Voce locale non disponibile")
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(pcm)
    return buf.getvalue()


def _state(s):
    if s.state in ("ascolto", "parla") and time.monotonic() > getattr(s, "until", 0):
        s.state = "riposo"
    return s.state


def stato(s):
    status = core.provider.status()
    ok = status.get("model_available") is True
    return dict(status, mode=PROFILO, stato=_state(s), last_error=s.error,
                servizi=[{"nome": "Cervello", "ok": ok, "nota": status.get("error") or ""},
                         {"nome": "Telegram", "ok": False, "nota": "disabilitato"},
                         {"nome": "Posta", "ok": False, "nota": "disabilitata"}],
                motore=status["model"] if ok else "Non verificato",
                ragionamento="profondo" if s.deep else "rapido", proposte=[])


class H(BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; media-src 'self' blob:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        super().end_headers()

    def _send(self, data, content_type, code=200):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _json(self, data, code=200):
        self._send(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", code)

    def _origin_ok(self):
        port = self.server.server_address[1]
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        if self.client_address[0] != "127.0.0.1" or self.headers.get("Host") not in hosts:
            return False
        if self.headers.get("Sec-Fetch-Site") not in (None, "same-origin", "none"):
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin != "http://" + self.headers["Host"]:
            return False
        return True

    def _session(self):
        if not self._origin_ok():
            self._json({"errore": "Origine non autorizzata"}, 403)
            return None
        if valid(self.headers.get("X-Jarvis-Token", ""), self.server.auth_token):
            return native
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            sid = cookie["jarvis_session"].value
            with session_guard:
                s = sessions.get(sid)
            if s is not None:
                return s
        except (KeyError, ValueError):
            pass
        self._json({"errore": "Aprire Jarvis tramite URL di accesso locale."}, 401)
        return None

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        p = u.path
        if p == "/access":
            if not self._origin_ok():
                return self._json({"errore": "Origine non autorizzata"}, 403)
            key = urllib.parse.parse_qs(u.query).get("token", [""])[0]
            if not valid(key, self.server.auth_token):
                return self._json({"errore": "Token non valido"}, 401)
            sid = _new_session()
            if not sid:
                return self._json({"errore": "Limite sessioni raggiunto; riavviare Jarvis"}, 503)
            self.send_response(303)
            self.send_header("Set-Cookie", f"jarvis_session={sid}; HttpOnly; SameSite=Strict; Path=/")
            self.send_header("Location", "/")
            self.end_headers()
            return
        s = self._session()
        if s is None:
            return
        if p == "/stato":
            return self._json(stato(s))
        if p == "/config":
            return self._json({"nome": nome_utente(), "titolo": titolo(), "lat": "", "lon": "", "offline": OFFLINE, "browser_voice": False})
        if p == "/interazione":
            return self._json({"stato": _state(s)})
        if p == "/cervello":
            return self._json(memory.graph())
        if p == "/finestre":
            return self._json({"posta": [], "conversazione": s.conversation[:], "ragionamento": "profondo" if s.deep else "rapido"})
        if p == "/nota":
            return self._json(native.note if s is native else {"id": 0, "titolo": "", "testo": ""})
        if p == "/comando":
            return self._json(dict(native.command, voce=native.voice) if s is native else {"id": 0, "azione": "", "voce": False})
        if p == "/visibilita":
            return self._json({"modo": native.window_mode if s is native else "auto", "interazione": _state(s), "voce": s is native and native.voice})
        if p == "/rientro":
            return self._json({"testo": "Bentornato, " + titolo() + "."})
        web = (CARTELLA / "web").resolve()
        target = (web / ("index.html" if p == "/" else p.lstrip("/"))).resolve()
        if web in target.parents and target.is_file():
            types = {".png": "image/png", ".json": "application/manifest+json", ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript"}
            return self._send(target.read_bytes(), types.get(target.suffix, "application/octet-stream"))
        return self._json({"errore": "Non trovato"}, 404)

    def do_POST(self):
        s = self._session()
        if s is None:
            return
        try:
            n = int(self.headers.get("Content-Length", 0))
            if not 0 < n <= 65536 or self.headers.get_content_type() != "application/json":
                raise ValueError()
            d = json.loads(self.rfile.read(n))
            if not isinstance(d, dict):
                raise ValueError()
        except (ValueError, UnicodeError):
            return self._json({"errore": "Richiesta non valida"}, 400)
        p = self.path
        if p == "/chat":
            msg = d.get("message")
            if not isinstance(msg, str) or not msg.strip() or len(msg) > 16000:
                return self._json({"reply": "Richiesta non valida.", "neuroni": [], "pezzi": []}, 400)
            with s.lock:
                reply, nodes = core.chat(msg, s)
                error = s.error
                s.conversation.append({"id": time.time_ns(), "ora": time.strftime("%H:%M"), "tu": msg[:400], "jarvis": reply[:700]})
                del s.conversation[:-6]
            return self._json({"reply": reply, "neuroni": nodes, "pezzi": dividi(reply), "error": error}, 503 if error else 200)
        if p in ("/tts", "/tts_stream"):
            t = d.get("text")
            if not isinstance(t, str) or not 0 < len(t) <= 16000:
                return self._json({"errore": "Testo non valido"}, 400)
            try:
                wav = sintesi(t)
                if p == "/tts_stream":
                    with wave.open(io.BytesIO(wav)) as w:
                        return self._send(w.readframes(w.getnframes()), "application/octet-stream")
                return self._send(wav, "audio/wav")
            except Exception:
                return self._json({"errore": "Kokoro locale non disponibile; nessun fallback cloud."}, 503)
        if p == "/interazione":
            state = d.get("stato")
            if state == "fine_ascolto":
                state = "riposo"
            if state in ("ascolto", "riposo", "parla") and s.state != "elabora":
                s.state, s.until = state, time.monotonic() + 120
            return self._json({})
        if p == "/comando":
            action = d.get("azione")
            if action in ("ragiona", "rapido"):
                with s.lock:
                    s.deep = action == "ragiona"
            elif s is native:
                with s.lock:
                    if action in ("ascolta", "attesa"):
                        native.command.update(id=native.command["id"] + 1, azione=action)
                    elif action == "voce":
                        native.voice = not native.voice
                    elif action == "finestre":
                        options = ["auto", "sempre", "nascoste"]
                        native.window_mode = options[(options.index(native.window_mode) + 1) % 3]
            else:
                return self._json({"errore": "Comando riservato al client nativo"}, 403)
            return self._json({})
        return self._json({"errore": "Non trovato"}, 404)

    def log_message(self, *args):
        pass


def make_server(port=PORTA, auth_token=None):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    httpd.auth_token = auth_token or token(create=True)
    httpd.daemon_threads = True
    return httpd


if __name__ == "__main__":
    with make_server() as httpd:
        print(f"Jarvis {PROFILO}: http://127.0.0.1:{PORTA}", flush=True)
        httpd.serve_forever()
