#!/bin/bash
# Accende Jarvis: server (pagina web e cervello), bot Telegram, controllo della posta e orecchio col microfono.
# Le parti senza impostazioni nel .env (Telegram, posta) si spengono da sole con un messaggio.
# Per spegnere tutto: Ctrl+C in questa finestra.
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
[ -x .venv/bin/python ] && PY=.venv/bin/python
$PY server.py >> server.log 2>&1 &
sleep 3
if [ -d modelli/vosk-it ]; then $PY ascolta_sveglia.py >> ascolto.log 2>&1 & fi
$PY -c 'from impostazioni import PORTA; from local_auth import token; print(f"Apri http://127.0.0.1:{PORTA}/access?token={token()}")'
trap 'kill $(jobs -p) 2>/dev/null; echo; echo "Jarvis spento."' INT TERM
wait
