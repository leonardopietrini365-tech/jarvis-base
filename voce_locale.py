"""Voce locale di Jarvis: Kokoro, miscela Nicola 60% + George 40% (variante 3).

Nessuna quota e nessuna rete: il modello gira sul computer.
Restituisce audio PCM a 16 bit, 24 kHz, mono, lo stesso formato della voce Gemini.
"""
import re
import sys
import threading
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent / "modelli"
MODELLO = str(CARTELLA / "kokoro-v1.0.onnx")
VOCI_FILE = str(CARTELLA / "voices-v1.0.bin")

MISCELA = [("im_nicola", 0.6), ("bm_george", 0.4)]
VELOCITA = 1.1          # 1.0 normale, 1.2 più svelta, 0.9 più calma
FREQUENZA = 24000

_kokoro = None
_stile = None
_blocco = threading.Lock()


def disponibile():
    return Path(MODELLO).is_file() and Path(VOCI_FILE).is_file()


def _carica():
    global _kokoro, _stile
    if not disponibile():
        raise RuntimeError("Modello Kokoro non scaricato in modelli/.")
    with _blocco:
        if _kokoro is None:
            from kokoro_onnx import Kokoro
            k = Kokoro(MODELLO, VOCI_FILE)
            stile = None
            for voce, peso in MISCELA:
                v = k.get_voice_style(voce) * peso
                stile = v if stile is None else stile + v
            _kokoro, _stile = k, stile
    return _kokoro, _stile


def precarica():
    """Carica il modello in anticipo, così la prima frase non aspetta."""
    if not disponibile():
        return
    try:
        _carica()
    except Exception as e:
        print("Voce locale:", e, flush=True)


def pcm_locale(testo):
    """Genera l'audio di un testo e lo restituisce come bytes PCM 16 bit."""
    testo = (testo or "").strip()
    if not testo:
        return b""
    k, stile = _carica()
    import numpy as np

    with _blocco:
        campioni, _ = k.create(testo, voice=stile, speed=VELOCITA, lang="it")
    return (np.clip(campioni, -1.0, 1.0) * 32767).astype(np.int16).tobytes()


def pezzi_locali(testo):
    """Genera l'audio frase per frase: la prima parte subito, le altre a seguire."""
    for frase in re.split(r"(?<=[.!?…])\s+", (testo or "").strip()):
        if frase.strip():
            audio = pcm_locale(frase)
            if audio:
                yield audio


if __name__ == "__main__":
    import subprocess
    import wave

    Path("prova_voci").mkdir(exist_ok=True)
    pcm = pcm_locale("Buonasera, signore. Sistemi operativi e voce locale attiva.")
    with wave.open("prova_voci/voce_locale.wav", "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FREQUENZA)
        w.writeframes(pcm)
    if sys.platform == "darwin":
        subprocess.run(["afplay", "prova_voci/voce_locale.wav"])
    else:
        subprocess.run(["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", "prova_voci/voce_locale.wav"])
