"""Motore di inferenza e orchestrazione Fase 1, senza dipendenze esterne."""
import json
import re
import threading
import time
import urllib.request
import urllib.error
from dataclasses import dataclass, field
from typing import Protocol

MODELS = {
    "qwen3:4b-instruct-2507-q4_K_M": "0edcdef34593",
    "gpt-oss:20b": "f38aa0c53da5",
}


class ProviderError(RuntimeError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


class Provider(Protocol):
    def status(self) -> dict: ...
    def generate(self, messages: list, deep: bool = False) -> str: ...


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class OllamaProvider:
    def __init__(self, config):
        self.model = config.get("JARVIS_MODEL", next(iter(MODELS)))
        if self.model not in MODELS:
            raise ValueError("Modello non autorizzato nel profilo locale")
        self.base = "http://127.0.0.1:" + str(int(config.get("JARVIS_OLLAMA_PORT", "11434")))
        self.timeout = max(1, min(300, float(config.get("JARVIS_TIMEOUT", "90"))))
        self.context = max(512, min(32768, int(config.get("JARVIS_CONTEXT", "4096"))))
        self.temperature = max(0, min(2, float(config.get("JARVIS_TEMPERATURE", "0.3"))))
        self.max_tokens = max(64, min(8192, int(config.get("JARVIS_MAX_TOKENS", "800"))))
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def _request(self, path, body=None, timeout=2):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data,
                                         headers={"Content-Type": "application/json"})
        try:
            with self.opener.open(request, timeout=timeout) as response:
                return json.load(response)
        except (OSError, ValueError, urllib.error.URLError) as exc:
            raise ProviderError("runtime_unavailable", "Runtime Ollama non raggiungibile o risposta non valida.") from exc

    def status(self):
        result = {"runtime": "ollama", "runtime_available": False, "model_available": False,
                  "model": self.model, "version": None, "digest": None, "error": None}
        try:
            result["version"] = self._request("/api/version").get("version")
            result["runtime_available"] = True
            for item in self._request("/api/tags").get("models", []):
                if item.get("name") == self.model or item.get("model") == self.model:
                    digest = item.get("digest", "").removeprefix("sha256:")
                    # Registry prefix is a manifest identity check, not a full byte-level audit.
                    if re.fullmatch(r"[a-f0-9]{64}", digest) and digest.startswith(MODELS[self.model]):
                        result.update(model_available=True, digest=digest)
                    else:
                        result["error"] = "Digest del modello diverso dalla versione autorizzata."
                    break
            if not result["model_available"] and not result["error"]:
                result["error"] = "Modello non installato. Installarlo esplicitamente; nessun download automatico."
        except (ProviderError, AttributeError, TypeError, ValueError) as exc:
            result["error"] = str(exc) if isinstance(exc, ProviderError) else "Risposta di stato Ollama non valida."
        return result

    def generate(self, messages, deep=False):
        status = self.status()
        if not status["model_available"]:
            raise ProviderError("model_unavailable", status["error"] or "Modello non disponibile.")
        body = {"model": self.model, "messages": messages, "stream": False,
                "options": {"num_ctx": self.context, "temperature": self.temperature,
                            "num_predict": min(8192, self.max_tokens * (3 if deep else 1))}}
        if self.model == "gpt-oss:20b":
            body["think"] = "high" if deep else "low"
        result = self._request("/api/chat", body, self.timeout)
        try:
            reply = result["message"]["content"].strip()
        except (KeyError, TypeError, AttributeError) as exc:
            raise ProviderError("invalid_response", "Risposta Ollama non valida.") from exc
        if not reply:
            raise ProviderError("empty_response", "Il modello non ha prodotto una risposta.")
        return reply


class CloudProvider:
    """Provider esplicito, senza fallback, senza accesso a memoria o strumenti."""
    def __init__(self, config):
        self.kind = config.get("JARVIS_CLOUD_PROVIDER", "groq")
        if self.kind not in ("groq", "gemini"):
            raise ValueError("Provider cloud non valido")
        self.key = config.get("GROQ_API_KEY" if self.kind == "groq" else "GEMINI_API_KEY", "")
        self.model = config.get("JARVIS_CLOUD_MODEL", "openai/gpt-oss-20b" if self.kind == "groq" else "gemini-2.5-flash")
        self.timeout = max(1, min(300, float(config.get("JARVIS_TIMEOUT", "90"))))
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def status(self):
        return {"runtime": self.kind, "runtime_available": None, "model_available": None,
                "model": self.model, "version": None, "error": None if self.key else "Chiave cloud mancante"}

    def generate(self, messages, deep=False):
        if not self.key:
            raise ProviderError("missing_key", "Chiave cloud mancante.")
        headers = {"Content-Type": "application/json"}
        if self.kind == "groq":
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers["Authorization"] = "Bearer " + self.key
            body = {"model": self.model, "messages": messages, "max_completion_tokens": 2400 if deep else 800}
        else:
            if not re.fullmatch(r"[a-zA-Z0-9._-]+", self.model):
                raise ProviderError("invalid_model", "Modello cloud non valido.")
            url = "https://generativelanguage.googleapis.com/v1beta/models/" + self.model + ":generateContent"
            headers["x-goog-api-key"] = self.key
            body = {"system_instruction": {"parts": [{"text": messages[0]["content"]}]},
                    "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                                  "parts": [{"text": m["content"]}]} for m in messages[1:]]}
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(), headers)
            with self.opener.open(req, timeout=self.timeout) as response:
                result = json.load(response)
            if self.kind == "groq":
                reply = result["choices"][0]["message"]["content"]
            else:
                reply = "".join(p.get("text", "") for p in result["candidates"][0]["content"]["parts"] if not p.get("thought"))
            if not reply.strip():
                raise ValueError("empty")
            return reply.strip()
        except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError("cloud_error", "Provider cloud non disponibile.") from exc


@dataclass
class Session:
    history: list = field(default_factory=list)
    deep: bool = False
    state: str = "riposo"
    error: str | None = None
    conversation: list = field(default_factory=list)
    lock: object = field(default_factory=threading.RLock)


class Memory(Protocol):
    def save(self, text: str): ...
    def search(self, text: str) -> tuple[str, list]: ...


class Core:
    def __init__(self, provider: Provider, memory: Memory, offline=True):
        self.provider, self.memory, self.offline = provider, memory, offline
        self.commands = {}
        self.register("appunta", self._save)
        self.register("annota", self._save)
        self.register("segna che", self._save)
        self.register("ricordati che", self._save)
        self.register("scrivi da copiare", self._copy_note)

    def register(self, prefix, handler):
        if prefix in self.commands:
            raise ValueError("Comando già registrato")
        self.commands[prefix] = handler

    def _save(self, text, session):
        if not text.strip():
            return "Indichi cosa annotare."
        self.memory.save(text)
        return "Appuntato."

    def _copy_note(self, text, session):
        if not self.offline or not getattr(session, "allow_note", False):
            return "Finestra note disponibile solo dal client nativo locale."
        if not text.strip():
            return "Indichi il testo da preparare."
        reply = self.provider.generate([{"role": "system", "content": "Scrivi in italiano il testo richiesto da copiare, senza dichiarare azioni esterne."},
                                        {"role": "user", "content": text}], session.deep)
        session.note = {"id": time.time_ns(), "titolo": "TESTO DA COPIARE", "testo": reply}
        return "Testo pronto nella finestra note."

    def chat(self, text, session):
        with session.lock:
            session.state, session.error = "elabora", None
            try:
                return self._chat(text, session)
            except ProviderError as exc:
                session.error = exc.code
                return str(exc), []
            except (OSError, UnicodeError):
                session.error = "storage_error"
                return "Impossibile accedere alla memoria locale.", []
            finally:
                session.state = "riposo"

    def _chat(self, text, session):
        text = text.strip()
        lower = text.lower()
        for prefix, handler in self.commands.items():
            if lower == prefix or any(lower.startswith(prefix + c) for c in (" ", ":", ",")):
                return handler(text[len(prefix):].lstrip(" :,").replace("\n", " "), session), []
        if re.fullmatch(r"(jarvis[ ,]+)?(ragiona|ragioniamo|modalità ragionamento|pensa a fondo)[.!]?", lower):
            session.deep = True
            return "Modalità approfondita attiva.", []
        if lower in ("rapido", "basta così", "basta cosi", "fine del confronto"):
            session.deep = False
            return "Modalità rapida attiva.", []
        if re.search(r"\b(telegram|meteo|mail|email|posta|internet|web)\b", lower):
            return "Integrazione esterna disabilitata nella Fase 1.", []
        if any(p in lower for p in ("nei miei appunti", "nelle mie note", "cosa ricordi", "cosa avevo", "cosa ho scritto", "cosa sai dei miei appunti")):
            found, nodes = self.memory.search(text)
            return found or "Nessun appunto corrispondente.", nodes
        system = ("Sei Jarvis, assistente in italiano. Non inventare azioni, accessi o dati. "
                  "Non hai strumenti esterni. " + ("Spiega in modo approfondito." if session.deep else "Rispondi brevemente."))
        # Cloud only receives the explicit current input, not stored conversation or notes.
        messages = [{"role": "system", "content": system}]
        if self.offline:
            messages += session.history[-20:]
        messages.append({"role": "user", "content": text})
        reply = self.provider.generate(messages, session.deep)
        if self.offline:
            session.history = (session.history + messages[-1:] + [{"role": "assistant", "content": reply}])[-20:]
        return reply, []
