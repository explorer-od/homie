"""Stub for red commit (008/T05)."""

from collections.abc import Callable

from aiohttp import web

VerifyFn = Callable[[str, str], object]
MemoryFn = Callable[[object, str, dict[str, object]], tuple[int, dict[str, object]]]


def register_memory_routes(
    app: web.Application, verify: VerifyFn, on_memory: MemoryFn | None, auth_err: type[Exception]
) -> None:
    """Placeholder until 008/T05 green commit."""
    del app, verify, on_memory, auth_err
