"""Tool port and fake (PRT-1, PRT-2): one call to a configured tool server."""

from typing import Protocol

from harness.ports.errors import PortError, PortTimeoutError, ToolError


class ToolPort(Protocol):
    """Calls a named tool on a named, configured server.

    ``ToolError`` means nothing was done. ``PortTimeoutError`` means it may or
    may not have been done.
    """

    ERRORS: tuple[type[PortError], ...] = (ToolError, PortTimeoutError)

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Run one tool once and return its reply as untrusted text."""
        ...


class FakeTools:
    """In-memory tool servers for tests."""

    ERRORS: tuple[type[PortError], ...] = ToolPort.ERRORS

    def __init__(self) -> None:
        self.replies: dict[tuple[str, str], str] = {}
        self.calls: list[tuple[str, str, str]] = []
        self.fail_timeout = False

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Return the written reply for this tool."""
        if deadline_s <= 0 or self.fail_timeout:
            raise PortTimeoutError("tool deadline exceeded")
        reply = self.replies.get((connection, tool))
        if reply is None:
            raise ToolError("no such tool")
        self.calls.append((connection, tool, value))
        return reply
