"""The encrypted door for patches: its certificate, its fingerprint and what it lets in (020 R4).

A patch has no list of authorities and, before it connects, no clock. It trusts one certificate, by
the fingerprint in its setup text. So the certificate is made once, has no end, and is kept with the
data. Its key is encrypted with the main key.
"""

import asyncio
import hashlib
import hmac
import os
import secrets
import signal
import ssl
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from aiohttp import web
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from harness.ports.errors import StorageCorruptError, StorageError

IDENTITY_FILE = "patch_door.pem"
KEY_PURPOSE = b"homie patch door key"
STARTS = datetime(2020, 1, 1, tzinfo=UTC)
NEVER_ENDS = datetime(9999, 12, 31, 23, 59, 59, tzinfo=UTC)


@dataclass(frozen=True)
class DoorIdentity:
    """What proves to a patch that this is its own Homie."""

    fingerprint: str
    context: ssl.SSLContext = field(repr=False)


def _password(master_key: str) -> bytes:
    """A password for this file only, so the main key itself is never used here."""
    return hmac.new(master_key.encode(), KEY_PURPOSE, hashlib.sha256).hexdigest().encode()


def _new_identity(password: bytes) -> bytes:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Homie patch door")])
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(STARTS)
        .not_valid_after(NEVER_ENDS)
        .sign(key, hashes.SHA256())
    )
    locked = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(password),
    )
    return locked + certificate.public_bytes(serialization.Encoding.PEM)


def _write_once(path: Path, content: bytes) -> None:
    """Put the whole file there, or nothing. One that another start has made meanwhile stays."""
    draft = path.with_name(f".{path.name}.{secrets.token_hex(8)}")
    try:
        with os.fdopen(os.open(draft, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as out:
            out.write(content)
            out.flush()
            os.fsync(out.fileno())
        path.hardlink_to(draft)
    except FileExistsError:
        pass
    except OSError:
        raise StorageError("the patch door's identity could not be saved") from None
    finally:
        draft.unlink(missing_ok=True)


def _refuse_a_bare_key(content: bytes) -> None:
    """A key that opens without the password was not written by this door."""
    try:
        serialization.load_pem_private_key(content, password=None)
    except TypeError:  # it asks for a password, so it is encrypted
        return
    raise StorageCorruptError("the patch door's key is not encrypted")


def open_identity(data_dir: Path, master_key: str) -> DoorIdentity:
    """Read the door's identity, or make it at the first start.

    One that can't be read is never replaced: with a new one, every patch would refuse its Homie.
    """
    path, password = data_dir / IDENTITY_FILE, _password(master_key)
    if not path.exists():
        _write_once(path, _new_identity(password))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        content = path.read_bytes()
        _refuse_a_bare_key(content)
        certificate = x509.load_pem_x509_certificate(content)
        context.load_cert_chain(path, password=password)
    except (OSError, ValueError):  # a wrong password is an ssl.SSLError, which is an OSError
        raise StorageCorruptError("the patch door's identity cannot be read") from None
    return DoorIdentity(certificate.fingerprint(hashes.SHA256()).hex(), context)


def _nobody_waits() -> None:
    """Stands in where nobody wants to know that the doors are open."""


@dataclass(frozen=True)
class Places:
    """Where the two doors are."""

    host: str
    port: int
    patch_port: int


async def serve_both(
    app: web.Application,
    places: Places,
    identity: DoorIdentity,
    opened: Callable[[], None] = _nobody_waits,
) -> None:
    """Serve phones on one port and patches, encrypted, on the other, until told to stop.

    It is one application, so a yes on a phone reaches a patch that waits at the other door.
    """
    told = asyncio.Event()
    loop = asyncio.get_running_loop()
    runner = web.AppRunner(app)
    for name in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(name, told.set)
    try:
        await runner.setup()
        await web.TCPSite(runner, places.host, places.port).start()
        secure = web.TCPSite(runner, places.host, places.patch_port, ssl_context=identity.context)
        await secure.start()
        opened()
        await told.wait()
    finally:
        await runner.cleanup()
