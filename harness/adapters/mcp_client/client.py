"""The tool port over MCP: one tool call to one server the owner named (ADP-1)."""

import asyncio
import hashlib
import logging
from collections.abc import Mapping
from contextlib import suppress
from typing import Any
from urllib.parse import urlsplit

from mcp.client.client import Client

from harness.ports.errors import PortError, PortTimeoutError, ToolError
from harness.ports.tools import ToolPort

MAX_REPLY = 4000
CUT = " [cut short]"
MAX_PAGES = 5
# These write whole addresses and messages to the log, keys and words included (ADP-2).
for _noisy in ("mcp", "httpx", "httpx2", "httpcore", "httpcore2"):
    logging.getLogger(_noisy).setLevel(logging.CRITICAL + 1)


class McpTools:
    """Calls a tool with one argument, ``value``, and returns the text it replies with.

    A server is an address, or a server object when a test runs one in memory.
    """

    ERRORS: tuple[type[PortError], ...] = ToolPort.ERRORS

    def __init__(self, servers: Mapping[str, Any]) -> None:
        self._servers = dict(servers)

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Run one tool once. ``ToolError`` only when the request never left."""
        if deadline_s <= 0:
            raise PortTimeoutError("tool deadline exceeded")
        if connection not in self._servers:
            raise ToolError("no such tool server")
        return asyncio.run(self._call(self._servers[connection], tool, value, deadline_s))

    def target_digest(self, connection: str, *, deadline_s: float) -> str:
        """Return a stable digest of the configured destination for ``connection``."""
        if deadline_s <= 0:
            raise PortTimeoutError("tool deadline exceeded")
        server = self._servers.get(connection)
        if server is None:
            return ""
        if isinstance(server, str):
            parts = urlsplit(server)
            normalized = f"{parts.scheme.lower()}://{parts.netloc.lower()}{parts.path}"
            return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        name = getattr(server, "name", type(server).__name__)
        return hashlib.sha256(f"mem:{name}".encode()).hexdigest()

    async def _call(self, server: Any, tool: str, value: str, deadline_s: float) -> str:
        sent: list[bool] = []
        # The library's errors may hold what was sent, so none of them is passed on (ADP-2).
        with suppress(Exception):
            async with asyncio.timeout(deadline_s):
                return await self._exchange(server, tool, value, sent)
        if sent:
            raise PortTimeoutError("the tool did not answer clearly")
        raise ToolError("the tool server could not be reached, or has no such tool")

    async def _exchange(self, server: Any, tool: str, value: str, sent: list[bool]) -> str:
        async with Client(server) as client:
            if not await _offers(client, tool):
                raise ToolError("no such tool")
            sent.append(True)
            result = await client.call_tool(tool, {"value": value})
            texts = [block.text for block in result.content if block.type == "text"]
            if result.is_error or len(texts) != len(result.content):
                raise PortTimeoutError("the tool did not answer clearly")
            reply = "\n".join(texts)
            return reply if len(reply) <= MAX_REPLY else reply[: MAX_REPLY - len(CUT)] + CUT


async def _offers(client: Client, tool: str) -> bool:
    """Whether the server lists the tool, reading a few pages at most."""
    cursor: str | None = None
    for _ in range(MAX_PAGES):
        listed = await client.list_tools(cursor=cursor)
        if tool in [t.name for t in listed.tools]:
            return True
        cursor = listed.next_cursor
        if cursor is None:
            break
    return False
