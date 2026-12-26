"""The tool port over MCP: one tool call to one server the owner named (ADP-1)."""

import asyncio
from collections.abc import Mapping
from contextlib import suppress
from typing import Any

from mcp.client.client import Client

from harness.ports.errors import PortError, PortTimeoutError, ToolError
from harness.ports.tools import ToolPort

MAX_REPLY = 4000


class McpTools:
    """Calls a tool with one argument, ``value``, and returns the text it replies with.

    A server is an address, or a server object when a test runs one in memory.
    """

    ERRORS: tuple[type[PortError], ...] = ToolPort.ERRORS

    def __init__(self, servers: Mapping[str, Any]) -> None:
        raise NotImplementedError

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Run one tool once. ``ToolError`` only when the request never left."""
        raise NotImplementedError

    async def _call(self, server: Any, tool: str, value: str, deadline_s: float) -> str:
        raise NotImplementedError

    async def _exchange(self, server: Any, tool: str, value: str, sent: list[bool]) -> str:
        raise NotImplementedError
