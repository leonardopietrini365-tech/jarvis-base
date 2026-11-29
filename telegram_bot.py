"""Jarvis su Telegram, limitato al mittente della chat privata configurata."""

import argparse
import base64
import json
import re
import secrets
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener


_GROQ = "https://api.groq.com/openai/v1/audio/transcriptions"
_GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/"
_MAX_VOCALE = 5 * 1024 * 1024
_MAX_RISPOSTA_VOCALE = 15 * 1024 * 1024


class _SenzaRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_HTTPS = build_opener(_SenzaRedirect())


def _token(config):
    valore = config.get("TELEGRAM_BOT_TOKEN", "")
    if not re.fullmatch(r"[1-9][0-9]{0,20}:[A-Za-z0-9_-]{20,128}", valore):
        raise ValueError("Configura TELEGRAM_BOT_TOKEN con il token di BotFather.")
    return valore


def configurazione_telegram(config):
    token = _token(config)
    valore = config.get("TELEGRAM_CHAT_ID", "")
    if not re.fullmatch(r"[1-9][0-9]{0,15}", valore) or int(valore) >= 2**52:
        raise ValueError("Configura TELEGRAM_CHAT_ID con l’ID numerico positivo della tua chat privata.")
    return token, int(valore)


def telegram(token, metodo, *, attesa_rete=40, **parametri):
    if metodo not in {"getUpdates", "getFile", "sendMessage"}:
        raise ValueError("Operazione del bot non prevista.")
    url = f"https://api.telegram.org/bot{token}/{metodo}"
    try:
        with _HTTPS.open(Request(url, urlencode(parametri).encode()), timeout=attesa_rete) as risposta:
            dati = json.load(risposta)
        if not isinstance(dati, dict) or dati.get("ok") is not True or "result" not in dati:
            raise RuntimeError("Il servizio non ha confermato l’operazione Telegram.")
        esito = dati["result"]
        if metodo == "sendMessage":
            conferma = esito.get("chat") if isinstance(esito, dict) else None
            if (not isinstance(conferma, dict) or type(conferma.get("id")) is not int
                    or conferma["id"] != parametri.get("chat_id") or type(esito.get("message_id")) is not int):
                raise RuntimeError("Telegram non ha confermato l’invio nella chat prevista.")
        return esito
    except (URLError, OSError, ValueError):
        raise RuntimeError("Telegram non ha risposto correttamente.") from None


def messaggio_privato(update, chat_id=None):
    messaggio = update.get("message") if isinstance(update, dict) else None
    if not isinstance(messaggio, dict):
        return None
    chat, mittente = messaggio.get("chat"), messaggio.get("from")
    if not isinstance(chat, dict) or not isinstance(mittente, dict) or chat.get("type") != "private":
        return None
    contatto = chat.get("id")
    if (type(contatto) is not int or not 0 < contatto < 2**52 or type(mittente.get("id")) is not int
            or mittente["id"] != contatto or mittente.get("is_bot") is not False
            or any(k in messaggio for k in ("sender_chat", "forward_origin", "forward_date", "is_automatic_forward"))
            or (chat_id is not None and chat_id != contatto)):
        return None
    return messaggio


def _aggiornamenti(token, offset=0, timeout=0, limite=20):
    dati = telegram(token, "getUpdates", allowed_updates='["message"]', offset=offset, timeout=timeout, limit=limite)
    if not isinstance(dati, list):
        raise RuntimeError("Il servizio ha restituito un elenco Telegram non valido.")
    return [u for u in dati if isinstance(u, dict) and type(u.get("update_id")) is int and u["update_id"] >= 0]


def trova_chat(token):
    prova = secrets.token_urlsafe(12)
    print("Invia questo codice come testo nella chat privata con il tuo bot:", prova, flush=True)
    offset = 0
    scadenza = time.monotonic() + 120
    while time.monotonic() < scadenza:
        for update in _aggiornamenti(token, offset, timeout=15):
            offset = max(offset, update["update_id"] + 1)
            messaggio = messaggio_privato(update)
            if messaggio and messaggio.get("text") == prova:
                return messaggio["chat"]["id"]
    raise RuntimeError("Codice scaduto. Riprova dalla chat privata con il bot.")


def scarica_vocale(token, voce):
    file_id = voce.get("file_id")
    if not isinstance(file_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,512}", file_id):
        raise RuntimeError("Riferimento al vocale Telegram non valido.")
    dimensione = voce.get("file_size")
    if type(dimensione) is int and dimensione > _MAX_VOCALE:
        raise RuntimeError("Vocale Telegram oltre il limite di 5 MB.")
    risultato = telegram(token, "getFile", file_id=file_id)
    percorso = risultato.get("file_path", "") if isinstance(risultato, dict) else ""
    if not isinstance(percorso, str) or not re.fullmatch(r"voice/[A-Za-z0-9_-]+\.(?:oga|ogg|opus)", percorso):
        raise RuntimeError("Telegram non ha fornito un file vocale valido.")
    try:
        with _HTTPS.open(f"https://api.telegram.org/file/bot{token}/{percorso}", timeout=30) as risposta:
            audio = risposta.read(_MAX_VOCALE + 1)
    except (URLError, OSError):
        raise RuntimeError("Scaricamento del vocale Telegram non riuscito.") from None
    if not audio or len(audio) > _MAX_VOCALE:
        raise RuntimeError("Vocale Telegram vuoto o oltre il limite di 5 MB.")
    return audio


def trascrivi(audio, config):
    if config.get("GROQ_API_KEY"):
        limite = secrets.token_hex(16)
        corpo = (f'--{limite}\r\nContent-Disposition: form-data; name="model"\r\n\r\nwhisper-large-v3-turbo\r\n'
                 f'--{limite}\r\nContent-Disposition: form-data; name="language"\r\n\r\nit\r\n'
                 f'--{limite}\r\nContent-Disposition: form-data; name="file"; filename="vocale.ogg"\r\n'
                 "Content-Type: audio/ogg\r\n\r\n").encode() + audio + f"\r\n--{limite}--\r\n".encode()
        try:
            req = Request(_GROQ, corpo, {"Content-Type": f"multipart/form-data; boundary={limite}",
                                        "Authorization": "Bearer " + config["GROQ_API_KEY"]})
            with _HTTPS.open(req, timeout=40) as risposta:
                testo = json.load(risposta).get("text", "").strip()
            if testo:
                return testo
        except (URLError, OSError, TypeError, ValueError, AttributeError):
            print("Trascrizione Groq non disponibile.", flush=True)
    if config.get("GEMINI_API_KEY"):
        modello = config.get("MODELLO_GEMINI") or "gemini-3.5-flash-lite"
        if not re.fullmatch(r"[A-Za-z0-9._-]+", modello):
            return None
        corpo = json.dumps({"contents": [{"parts": [
            {"inline_data": {"mime_type": "audio/ogg", "data": base64.b64encode(audio).decode()}},
            {"text": "Trascrivi questo messaggio vocale in italiano. Rispondi solo con la trascrizione."}]}]}).encode()
        headers = {"Content-Type": "application/json", "x-goog-api-key": config["GEMINI_API_KEY"]}
        try:
            with _HTTPS.open(Request(_GEMINI + modello + ":generateContent", corpo, headers), timeout=40) as risposta:
                return json.load(risposta)["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (URLError, OSError, TypeError, ValueError, KeyError, IndexError, AttributeError):
            print("Trascrizione Gemini non disponibile.", flush=True)
    return None


def chiedi_a_jarvis(testo):
    from impostazioni import PORTA
    from jarvis_config import leggi_json_jarvis

    risposta = leggi_json_jarvis("/chat", {"message": testo}, timeout=120, base=f"http://127.0.0.1:{PORTA}").get("reply")
    if not isinstance(risposta, str) or not risposta.strip():
        raise RuntimeError("Jarvis non ha restituito una risposta.")
    return risposta


def invia_vocale(token, chat_id, testo):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return
    from impostazioni import PORTA
    from jarvis_config import richiesta_jarvis

    with tempfile.TemporaryDirectory(prefix="jarvis-voce-") as directory:
        wav, ogg = Path(directory) / "jarvis.wav", Path(directory) / "jarvis.ogg"
        with richiesta_jarvis("/tts", {"text": testo[:1200]}, timeout=90, base=f"http://127.0.0.1:{PORTA}") as risposta:
            audio = risposta.read(_MAX_RISPOSTA_VOCALE + 1)
        if not audio or len(audio) > _MAX_RISPOSTA_VOCALE:
            raise RuntimeError("La risposta vocale supera il limite di lettura o è vuota.")
        wav.write_bytes(audio)
        subprocess.run([ffmpeg, "-nostdin", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libopus",
                        "-b:a", "32k", str(ogg)], check=True, timeout=30, stderr=subprocess.DEVNULL)
        limite = secrets.token_hex(16)
        corpo = (f'--{limite}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat_id}\r\n'
                 f'--{limite}\r\nContent-Disposition: form-data; name="voice"; filename="jarvis.ogg"\r\n'
                 "Content-Type: audio/ogg\r\n\r\n").encode() + ogg.read_bytes() + f"\r\n--{limite}--\r\n".encode()
        req = Request(f"https://api.telegram.org/bot{token}/sendVoice", corpo,
                      {"Content-Type": f"multipart/form-data; boundary={limite}"})
        with _HTTPS.open(req, timeout=40) as risposta:
            if json.load(risposta).get("ok") is not True:
                raise RuntimeError("Telegram non ha confermato l’invio del vocale.")


def gestisci_update(update, token, chat_id, config):
    messaggio = messaggio_privato(update, chat_id)
    if messaggio is None:
        return
    testo, vocale = messaggio.get("text"), messaggio.get("voice")
    if isinstance(vocale, dict):
        if config.get("JARVIS_TELEGRAM_VOCALI") != "1":
            telegram(token, "sendMessage", chat_id=chat_id,
                     text="I vocali sono disattivati. Puoi scrivermi qui.")
            return
        try:
            testo = trascrivi(scarica_vocale(token, vocale), config)
        except RuntimeError:
            testo = None
        if not testo:
            telegram(token, "sendMessage", chat_id=chat_id, text="Non sono riuscito a capire il vocale. Riprova.")
            return
    if not isinstance(testo, str) or not testo.strip() or testo.startswith("/"):
        return
    if len(testo) > 4000 or "\x00" in testo:
        telegram(token, "sendMessage", chat_id=chat_id, text="Invia un messaggio di massimo 4000 caratteri.")
        return
    try:
        risposta = chiedi_a_jarvis(testo)
    except (OSError, RuntimeError, ValueError):
        risposta = "Il server Jarvis non ha risposto. Verifica che sia acceso e configurato."
    # Telegram accetta al massimo 4096 caratteri per messaggio.
    for inizio in range(0, len(risposta), 2000):
        telegram(token, "sendMessage", chat_id=chat_id, text=risposta[inizio:inizio + 2000])
    if isinstance(vocale, dict):
        try:
            invia_vocale(token, chat_id, risposta)
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError):
            print("Risposta vocale Telegram non disponibile.", flush=True)


def main():
    from impostazioni import env

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trova-chat", action="store_true")
    args = parser.parse_args()
    try:
        if args.trova_chat:
            print(f"L’ID della tua chat privata è {trova_chat(_token(env))}. Salvalo in TELEGRAM_CHAT_ID.")
            return
        token, chat_id = configurazione_telegram(env)
    except ValueError as errore:
        parser.exit(78, f"{errore}\n")
    except RuntimeError as errore:
        parser.exit(1, f"{errore}\n")

    print("Bot Telegram in ascolto sulla chat privata configurata.", flush=True)
    offset = None
    while True:
        try:
            # Non rieseguire messaggi rimasti in coda prima di un avvio o riavvio.
            if offset is None:
                precedenti = _aggiornamenti(token, offset=-1, limite=1)
                offset = precedenti[-1]["update_id"] + 1 if precedenti else 0
            for update in _aggiornamenti(token, offset, timeout=25):
                if update["update_id"] < offset:
                    continue
                offset = update["update_id"] + 1
                try:
                    gestisci_update(update, token, chat_id, env)
                except RuntimeError:
                    print("Telegram non ha confermato la risposta.", flush=True)
        except RuntimeError:
            print("Contatto con Telegram interrotto. Nuovo tentativo fra poco.", flush=True)
            time.sleep(5)


if __name__ == "__main__":
    main()
