"""Which doors the server opens: the one for phones, and the encrypted one for patches."""

import asyncio
from collections.abc import Callable

from aiohttp import web

from harness.adapters.web.patch_door import Places, open_identity, serve_both
from harness.app.keys import ConfigError
from harness.app.owner import say_patch_door
from harness.app.settings import Settings
from harness.ports.errors import StorageError


def serving(settings: Settings) -> Callable[..., None]:
    """How to serve: one door, or two when patches have a port of their own."""
    if not settings.patch_port:
        return web.run_app
    try:
        identity = open_identity(settings.data_dir, settings.master_key)
    except StorageError as error:
        raise ConfigError(f"HOMIE_PATCH_PORT: {error}") from None

    def serve(app: web.Application, *, host: str, port: int) -> None:
        places = Places(host, port, settings.patch_port)
        asyncio.run(
            serve_both(
                app,
                places,
                identity,
                opened=lambda: say_patch_door(places.patch_port, identity.fingerprint),
            )
        )

    return serve
