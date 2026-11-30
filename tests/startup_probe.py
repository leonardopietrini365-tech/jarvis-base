"""Avvio reale in sottoprocesso isolato, nessun segreto nei log."""
import faulthandler
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FILES = ("impostazioni.py", "server.py", "local_ai.py", "local_memory.py", "local_auth.py", "cervello.py", "browser_sessions.py")
CHILD = """
import time, faulthandler
start = time.monotonic()
def mark(name):
    print(f'{name} {time.monotonic()-start:.6f}s', flush=True)
mark('interpreter_ready')
faulthandler.dump_traceback_later(8, repeat=False)
mark('import_begin')
import server, local_auth
from pathlib import Path
local_auth.TOKEN_FILE = Path.cwd() / 'private' / 'token'
mark('import_end')
assert server.OFFLINE
mark('make_begin')
s = server.make_server(0, marker=mark)
port = s.server_address[1]
mark('make_end')
mark('close_begin')
s.server_close()
mark('close_end')
import socket
with socket.socket() as check:
    check.bind(('127.0.0.1', port))
mark('socket_released')
faulthandler.cancel_dump_traceback_later()
mark('exit_begin')
"""


def probe(repeats=3):
    root = Path(__file__).resolve().parents[1]
    durations = []
    failures = []
    with tempfile.TemporaryDirectory() as td:
        for name in FILES:
            shutil.copyfile(root / name, Path(td) / name)
        env = {k:v for k,v in os.environ.items() if not k.startswith(("JARVIS_", "GROQ_", "GEMINI_", "OLLAMA_"))}
        for i in range(repeats):
            start = time.monotonic()
            p = subprocess.Popen([sys.executable, "-u", "-c", CHILD], cwd=td, env=env,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                out, err = p.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                out, err = p.communicate()
                failures.append("timeout")
            elapsed = time.monotonic()-start
            durations.append(elapsed)
            print(f"startup {'fresh directory/token' if i == 0 else 'warm token'} attempt={i+1} total={elapsed:.6f}s rc={p.returncode}", flush=True)
            print(out.decode("utf-8", "replace"), flush=True)
            print(err.decode("utf-8", "replace"), flush=True)
            if p.returncode != 0 or elapsed > 10 or b"socket_released" not in out:
                failures.append(f"attempt {i+1}")
    print("startup distribution", durations, "max", max(durations), flush=True)
    if failures:
        raise AssertionError("Startup probe failed: " + ", ".join(failures))


if __name__ == "__main__":
    probe(3)
