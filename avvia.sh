#!/bin/bash
cd "$(dirname "$0")" || exit 1
umask 077
PY=${PYTHON:-python3}
[ -x .venv/bin/python ] && PY=.venv/bin/python
if [ $# -gt 0 ] && { [ "$#" -ne 1 ] || [ "$1" != --web ]; }; then
  echo "Uso: ./avvia.sh [--web]" >&2
  exit 2
fi

PORTA=$("$PY" -c 'from impostazioni import PORTA; print(PORTA)') || exit 1
pids=()
ferma() {
  if [ ${#pids[@]} -gt 0 ]; then
    kill "${pids[@]}" 2>/dev/null
    wait "${pids[@]}" 2>/dev/null
  fi
}
trap ferma EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"$PY" server.py >> server.log 2>&1 &
server_pid=$!
pids+=("$server_pid")
if ! "$PY" - "$server_pid" <<'PYTHON'
import os
import sys
import time
from impostazioni import PORTA
from jarvis_config import leggi_json_jarvis

for _ in range(20):
    time.sleep(0.25)
    try:
        os.kill(int(sys.argv[1]), 0)
    except OSError:
        break
    try:
        if leggi_json_jarvis("/salute", base=f"http://127.0.0.1:{PORTA}", timeout=0.5).get("ok"):
            sys.exit(0)
    except (OSError, ValueError):
        pass
sys.exit(1)
PYTHON
then
  echo "Jarvis non si è avviato. Controlla server.log." >&2
  exit 1
fi

if [ "${1:-}" != --web ]; then
  if "$PY" -c 'from impostazioni import env; raise SystemExit(not (env.get("TELEGRAM_BOT_TOKEN") and env.get("TELEGRAM_CHAT_ID")))'; then
    "$PY" telegram_bot.py >> telegram.log 2>&1 & pids+=("$!")
  fi
  if "$PY" -c 'from impostazioni import env; raise SystemExit(env.get("JARVIS_POSTA_AVVISI") != "1")'; then
    "$PY" controlla_posta.py >> posta.log 2>&1 & pids+=("$!")
  fi
  if [ -d modelli/vosk-it ]; then
    "$PY" ascolta_sveglia.py >> ascolto.log 2>&1 & pids+=("$!")
  fi
fi

echo "Jarvis acceso su http://127.0.0.1:$PORTA. Premi Ctrl+C per fermarlo."
wait "$server_pid"
