"""Token locale privato per utente e worktree. Mai stampare il segreto."""
import csv
import hashlib
import hmac
import os
import secrets
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from impostazioni import CARTELLA

ROOT = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) if os.name == "nt" else Path.home()
TOKEN_FILE = ROOT / ".jarvis-auth" / hashlib.sha256(str(CARTELLA).encode()).hexdigest()[:24] / "token"


def _private_directory():
    directory = TOKEN_FILE.parent
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir():
        raise RuntimeError("Directory token non valida")
    if os.name == "posix":
        info = directory.stat()
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise RuntimeError("Directory token non privata (richiesto 0700)")
    elif os.name == "nt":
        # Set an inheritable, non-inherited DACL before creating any secret.
        # The physical second-user test remains mandatory.
        raw = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"],
                                      text=True, timeout=5)
        sid = next(csv.reader(raw.splitlines()))[1]
        if not sid.startswith("S-1-"):
            raise RuntimeError("SID utente non valido")
        # Reset existing ACL to inherited baseline, then replace inheritance
        # and grant only the current user. For an existing directory, never
        # temporarily reset ACL while a token exists.
        subprocess.run(["icacls", str(directory), "/inheritance:r", "/grant:r",
                        "*" + sid + ":(OI)(CI)F"], check=True, timeout=5,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if TOKEN_FILE.exists():
            subprocess.run(["icacls", str(TOKEN_FILE), "/inheritance:r", "/grant:r",
                            "*" + sid + ":F"], check=True, timeout=5,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _read():
    if TOKEN_FILE.is_symlink():
        raise RuntimeError("Token locale non valido")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(TOKEN_FILE, flags)
    with os.fdopen(fd, "r", encoding="ascii") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise RuntimeError("Token locale non valido")
        if os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise RuntimeError("Permessi token non sicuri")
        value = file.read(128).strip()
    if len(value) != 43 or not all(c.isascii() and (c.isalnum() or c in "-_") for c in value):
        raise RuntimeError("Token locale non valido")
    return value


def token(create=False):
    if create:
        _private_directory()
        try:
            fd = os.open(TOKEN_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "w", encoding="ascii") as file:
                file.write(secrets.token_urlsafe(32))
    return _read()


def rotate():
    _private_directory()
    fd, path = tempfile.mkstemp(dir=TOKEN_FILE.parent)
    try:
        with os.fdopen(fd, "w", encoding="ascii") as file:
            file.write(secrets.token_urlsafe(32))
            file.flush()
            os.fsync(file.fileno())
        os.replace(path, TOKEN_FILE)
    finally:
        if os.path.exists(path):
            os.unlink(path)


def valid(value, expected):
    return isinstance(value, str) and hmac.compare_digest(value.encode(), expected.encode())


if __name__ == "__main__":
    if sys.argv[1:] == ["rotate"]:
        rotate()
        print("Token ruotato. Le sessioni precedenti saranno rifiutate.")
    elif sys.argv[1:] == ["path"]:
        print(TOKEN_FILE)
    else:
        raise SystemExit("Uso: python -m local_auth path | rotate")
