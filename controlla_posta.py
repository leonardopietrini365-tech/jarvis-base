"""Controlla le email marcate Importante da Gmail e segnala soltanto il conteggio."""

import argparse
import json
import os
import tempfile
import time
from pathlib import Path

from gmail_lettura import Gmail


def _leggi_json(percorso, predefinito):
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return predefinito


def _salva_json(percorso, dati):
    fd, nome = tempfile.mkstemp(dir=percorso.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(dati, file, ensure_ascii=False)
        os.replace(nome, percorso)
    finally:
        Path(nome).unlink(missing_ok=True)


def controlla(config, cartella, notifica):
    if config.get("JARVIS_POSTA_AVVISI") != "1":
        raise RuntimeError("Gli avvisi sono disattivati. Imposta JARVIS_POSTA_AVVISI=1 per autorizzarli.")
    posta = Gmail(config)
    file_viste = cartella / "posta_viste.json"
    registro = _leggi_json(file_viste, {})
    cronologia = registro.get("viste") if isinstance(registro, dict) and registro.get("account") == posta.account else None
    prima_volta = not isinstance(cronologia, list)
    viste = [id_mail for id_mail in cronologia or [] if isinstance(id_mail, str)] if not prima_volta else []
    trovate = posta.elenco(massimo=50, giorni=2, importanti=True)
    gia_viste = set(viste)
    nuove = [id_mail for id_mail in dict.fromkeys(trovate) if id_mail not in gia_viste]
    _salva_json(file_viste, {"account": posta.account, "viste": (viste + list(reversed(nuove)))[-500:]})

    if prima_volta or not nuove:
        print("Posta: controllo iniziale completato." if prima_volta else "Posta: nessun nuovo messaggio importante.", flush=True)
        return 0
    n = len(nuove)
    testo = "Gmail segnala un nuovo messaggio importante." if n == 1 else f"Gmail segnala {n} nuovi messaggi importanti."
    testo += " Apri Gmail per leggerli."
    file_avvisi = cartella / "posta_importanti.json"
    avvisi = _leggi_json(file_avvisi, [])
    avvisi = avvisi if isinstance(avvisi, list) else []
    _salva_json(file_avvisi, (avvisi + [{"ora": time.strftime("%d/%m %H:%M"), "testo": testo}])[-20:])
    if not notifica(testo):
        print("Posta: avviso salvato in Jarvis, invio Telegram non confermato.", flush=True)
    return n


def main():
    from impostazioni import CARTELLA, env

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--una-volta", action="store_true")
    argomenti = parser.parse_args()
    if env.get("JARVIS_POSTA_AVVISI") != "1":
        parser.exit(78, "Avvisi disattivati. Imposta JARVIS_POSTA_AVVISI=1 per autorizzarli.\n")
    try:
        minuti = int(env.get("CONTROLLA_POSTA_MINUTI", "30"))
        if not 1 <= minuti <= 1440:
            raise ValueError
    except ValueError:
        parser.exit(78, "CONTROLLA_POSTA_MINUTI deve essere un intero tra 1 e 1440.\n")
    from server import invia_telegram

    while True:
        try:
            controlla(env, CARTELLA, invia_telegram)
        except (OSError, RuntimeError):
            print("Il controllo Gmail non è riuscito. Verifica il collegamento e lo stato del servizio.", flush=True)
            if argomenti.una_volta:
                return 1
        if argomenti.una_volta:
            return 0
        time.sleep(minuti * 60)


if __name__ == "__main__":
    raise SystemExit(main())
