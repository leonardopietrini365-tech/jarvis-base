"""Autenticazione locale condivisa dai client nativi."""
import hmac
import os
import secrets
from pathlib import Path
from impostazioni import CARTELLA

TOKEN_FILE = CARTELLA / ".jarvis-token"


def token(create=False):
    if create:
        try:
            fd = os.open(TOKEN_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w") as file:
                file.write(secrets.token_urlsafe(32))
    if TOKEN_FILE.is_symlink() or not TOKEN_FILE.is_file():
        raise RuntimeError("Token locale assente o non valido")
    if os.name == "posix" and TOKEN_FILE.stat().st_mode & 0o077:
        raise RuntimeError("Permessi token non sicuri: impostare chmod 600")
    value = TOKEN_FILE.read_text().strip()
    if len(value) < 32:
        raise RuntimeError("Token locale non valido")
    return value


def valid(value, expected):
    return hmac.compare_digest(str(value).encode(), expected.encode())
