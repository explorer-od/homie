"""The encrypted door for patches: its certificate, its fingerprint and what it lets in."""

import ssl
from dataclasses import dataclass
from pathlib import Path

from aiohttp import web


@dataclass(frozen=True)
class DoorIdentity:
    """What proves to a patch that this is its own Homie."""

    fingerprint: str
    context: ssl.SSLContext


def open_identity(_data_dir: Path, _master_key: str) -> DoorIdentity:
    """Read the door's identity, or make it at the first start."""
    return DoorIdentity("", ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER))


@dataclass(frozen=True)
class Places:
    """Where the two doors are."""

    host: str
    port: int
    patch_port: int


async def serve_both(app: web.Application, places: Places, identity: DoorIdentity) -> None:
    """Serve phones on one port and patches, encrypted, on the other."""
    _ = (app, places, identity)
