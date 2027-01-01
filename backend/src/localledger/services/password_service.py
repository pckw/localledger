"""Password for the server mode: only a salted scrypt hash is stored (ADR 0013)."""

import base64
import hashlib
import os
import secrets
from pathlib import Path

MIN_PASSWORD_LENGTH = 10

# About 16 MB of memory per check: fine for a Raspberry Pi with 1 GB.
_N, _R, _P = 2**14, 8, 1
_SCHEME = "scrypt"


def _derive(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = _derive(password, salt, _N, _R, _P)
    encoded = (base64.b64encode(value).decode("ascii") for value in (salt, digest))
    return "$".join([_SCHEME, str(_N), str(_R), str(_P), *encoded])


def verify_password(password: str, stored: str) -> bool:
    scheme, n, r, p, salt, digest = stored.split("$")
    if scheme != _SCHEME:
        raise ValueError(f"Unbekanntes Passwortformat: {scheme}")
    actual = _derive(password, base64.b64decode(salt), int(n), int(r), int(p))
    return secrets.compare_digest(actual, base64.b64decode(digest))


def save_password(path: Path, password: str) -> None:
    """Store the hash in a file only the current user can read."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.tmp")
    temporary.unlink(missing_ok=True)
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(hash_password(password) + "\n")
    temporary.replace(path)


def load_password_hash(path: Path) -> str | None:
    """The stored hash, or ``None`` if no password has been set."""
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8").strip() or None
