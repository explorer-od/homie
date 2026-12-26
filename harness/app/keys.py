"""The main key: read from a file and made once (APP-1)."""

import os
import secrets
import stat
from pathlib import Path

MIN_FILE_KEY_LEN = 32
MIN_DIFFERENT_CHARACTERS = 10
EXAMPLES = ("change-me", "changeme", "example", "replace", "secret-key", "test-key")


class ConfigError(ValueError):
    """Raised when a required or optional setting is invalid."""


def read_key_file(path: Path, data_dir: Path) -> str:
    """Return the key in the file, or refuse a file that isn't safe to use."""
    name = "HOMIE_MASTER_KEY_FILE"
    try:
        # One open: the file that is checked is the file that is read. O_NONBLOCK so a pipe
        # with that name can't hang the start. Links are followed, as cloud secret mounts use them.
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK), "rb") as stream:
            mode = os.fstat(stream.fileno()).st_mode
            if not stat.S_ISREG(mode):
                raise ConfigError(f"{name}: not found as a file")
            text = stream.read().decode("utf-8").strip()
    except IsADirectoryError:
        raise ConfigError(f"{name}: not found as a file") from None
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
