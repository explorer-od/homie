"""The tool port over MCP: one tool call to one server the owner named (ADP-1)."""

import asyncio
from collections.abc import Mapping
from contextlib import suppress
from typing import Any

from mcp.client.client import Client

from harness.ports.errors import PortError, PortTimeoutError, ToolError
from harness.ports.tools import ToolPort

MAX_REPLY = 4000
CUT = ""  # not implemented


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
            listed = await client.list_tools()
            if tool not in [t.name for t in listed.tools]:
                raise ToolError("no such tool")
            sent.append(True)
            result = await client.call_tool(tool, {"value": value})
            texts = [block.text for block in result.content if block.type == "text"]
            if result.is_error or len(texts) != len(result.content):
                raise PortTimeoutError("the tool did not answer clearly")
            return "\n".join(texts)[:MAX_REPLY]
