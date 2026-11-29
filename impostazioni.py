"""Impostazioni di Jarvis: legge il file .env (vedi .env.example) e dà valori di partenza sensati.

Ogni programma di Jarvis fa:  from impostazioni import env, nome_utente
"""
import os
from pathlib import Path
from urllib.parse import urlsplit

CARTELLA = Path(__file__).resolve().parent
FILE_ENV = CARTELLA / ".env"


def _leggi_env():
    valori = {}
    righe = FILE_ENV.read_text(encoding="utf-8").splitlines() if FILE_ENV.is_file() else []
    for riga in righe:
        riga = riga.strip()
        if "=" in riga and not riga.startswith("#"):
            chiave, valore = riga.split("=", 1)
            valore = valore.split(" #", 1)[0].split("\t#", 1)[0]      # commenti in fondo alla riga
            valori[chiave.strip()] = valore.strip().strip('"').strip("'")
    nomi = {"NOME", "TITOLO", "LAT", "LON", "MODELLO_GEMINI", "VOCE_GEMINI", "EMAIL_ESCLUDI", "CONTROLLA_POSTA_MINUTI"}
    prefissi = ("JARVIS_", "GEMINI_", "GROQ_", "TAVILY_", "TELEGRAM_", "GMAIL_")
    valori.update({nome: valore for nome, valore in os.environ.items() if nome in nomi or nome.startswith(prefissi)})
    return valori


env = _leggi_env()

def nome_utente():
    """Come Jarvis chiama chi lo usa (NOME nel .env)."""
    return env.get("NOME", "").strip()


def titolo():
    """Come Jarvis si rivolge all'utente: di base "signore" (TITOLO nel .env, per esempio "signora")."""
    return env.get("TITOLO", "signore").strip() or "signore"


try:
    PORTA = int(env.get("JARVIS_PORTA") or "8765")
except ValueError as errore:
    raise SystemExit("JARVIS_PORTA deve essere un numero fra 1 e 65535.") from errore
if not 1 <= PORTA <= 65535:
    raise SystemExit("JARVIS_PORTA deve essere un numero fra 1 e 65535.")
HOST = (env.get("JARVIS_HOST") or "127.0.0.1").strip()
PASSWORD = env.get("JARVIS_PASSWORD", "")


def origine_https(valore):
    if not valore:
        return ""
    try:
        url = urlsplit(valore)
        if (url.scheme == "https" and url.hostname and not url.username and not url.password
                and url.path in ("", "/") and not url.query and not url.fragment
                and not any(c.isspace() for c in url.netloc) and "\\" not in url.netloc):
            host = url.hostname.lower()
            porta = url.port
            if ":" in host:
                host = f"[{host}]"
            return f"https://{host}" + (f":{porta}" if porta not in (None, 443) else "")
    except ValueError:
        pass
    raise SystemExit("JARVIS_ORIGINE deve essere un’origine HTTPS, senza percorso o credenziali.")


ORIGINE = origine_https(env.get("JARVIS_ORIGINE", "").strip())
