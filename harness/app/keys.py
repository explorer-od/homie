"""The main key: read from a file, made once, and matched against the stored data (APP-1)."""

import hashlib
import hmac
import os
import secrets
import stat
from pathlib import Path

MIN_FILE_KEY_LEN = 32
MIN_DIFFERENT_CHARACTERS = 10
EXAMPLES = ("change-me", "changeme", "example", "replace", "secret-key", "test-key")
MARK = "key.check"
MARK_MESSAGE = b"homie-key-check-1"


class ConfigError(ValueError):
    """Raised when a required or optional setting is invalid."""


def read_key_file(path: Path, data_dir: Path) -> str:
    """Return the key in the file, or refuse a file that isn't safe to use."""
    name = "HOMIE_MASTER_KEY_FILE"
    try:
        mode = path.stat().st_mode
        if not stat.S_ISREG(mode):
            raise ConfigError(f"{name}: not found as a file")
        text = path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        raise ConfigError(f"{name}: key file not found or unreadable; run set-up") from None
    if stat.S_IMODE(mode) & 0o077:
        raise ConfigError(f"{name}: readable by others; run chmod 600 on it")
    if path.resolve().is_relative_to(data_dir.resolve()):
        raise ConfigError(f"{name}: the key is inside the data folder; keep it elsewhere")
    if any(example in text.lower() for example in EXAMPLES):
        raise ConfigError(f"{name}: this is an example value, not a key")
    if len(text) < MIN_FILE_KEY_LEN or len(set(text)) < MIN_DIFFERENT_CHARACTERS:
        raise ConfigError(f"{name}: the key is too weak; make one with set-up")
    return text


def create_key_file(path: Path) -> bool:
    """Make a new key readable only by its owner. Never replace one; say whether it was made."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        return False
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(secrets.token_urlsafe(32) + "\n")
    return True


def confirm_key(data_dir: Path, master_key: str) -> None:
    """Refuse a key that isn't the one the stored data was written with.

    The first start records a mark made from the key. Data written before marks existed
    gets the mark of whatever key starts it first.
    """
    mark = hmac.new(master_key.encode("utf-8"), MARK_MESSAGE, hashlib.sha256).hexdigest()
    path = data_dir / MARK
    try:
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        if not hmac.compare_digest(path.read_bytes(), mark.encode("ascii")):
            raise ConfigError(
                "HOMIE_MASTER_KEY is not the key this data was written with"
            ) from None
        return
    with os.fdopen(handle, "w", encoding="ascii") as stream:
        stream.write(mark)
