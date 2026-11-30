"""Impostazioni di Jarvis: legge il file .env (vedi .env.example) e dà valori di partenza sensati.

Ogni programma di Jarvis fa:  from impostazioni import env, nome_utente
"""
from pathlib import Path
import os

CARTELLA = Path(__file__).resolve().parent
FILE_ENV = CARTELLA / ".env"


def _leggi_env():
    valori = {}
    if not FILE_ENV.exists():
        return valori
    for riga in FILE_ENV.read_text(encoding="utf-8").splitlines():
        riga = riga.strip()
        if "=" in riga and not riga.startswith("#"):
            chiave, valore = riga.split("=", 1)
            valore = valore.split(" #", 1)[0].split("\t#", 1)[0]      # commenti in fondo alla riga
            valori[chiave.strip()] = valore.strip().strip('"').strip("'")
    return valori


env = _leggi_env()
env.update({k: v for k, v in os.environ.items() if k.startswith(("JARVIS_", "GROQ_", "GEMINI_", "OLLAMA_"))})
PROFILO = env.get("JARVIS_PROFILE", "local").lower()
if PROFILO not in ("local", "cloud"):
    raise SystemExit("JARVIS_PROFILE deve essere local o cloud")
OFFLINE = PROFILO == "local"



def nome_utente():
    """Come Jarvis chiama chi lo usa (NOME nel .env)."""
    return env.get("NOME", "").strip()


def titolo():
    """Come Jarvis si rivolge all'utente: di base "signore" (TITOLO nel .env, per esempio "signora")."""
    return env.get("TITOLO", "signore").strip() or "signore"


PORTA = int(env.get("JARVIS_PORTA", "8765"))
HOST = "127.0.0.1"  # loopback anche in cloud nella fase 1
