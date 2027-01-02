"""Which doors the server opens: the one for phones, and the encrypted one for patches."""

from collections.abc import Callable

from aiohttp import web

from harness.app.settings import Settings


def serving(_settings: Settings) -> Callable[..., None]:
    """How to serve: one door, or two when patches have a port of their own."""
    return web.run_app
