"""ToolPort wrapper that routes live calls to EnvironmentService's selected binding."""

from collections.abc import Callable

from harness.ports.tools import ToolPort


class BoundTools(ToolPort):
    """Routes ToolPort calls to the permitted destination selected for the active request."""

    def __init__(self, inner: ToolPort, resolve: Callable[[str], str]) -> None:
        self._inner = inner
        self._resolve = resolve

    def target_digest(self, connection: str, *, deadline_s: float) -> str:
        """Delegate target digest lookup to the resolved permitted connection."""
        return self._inner.target_digest(self._resolve(connection), deadline_s=deadline_s)

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Delegate tool invocation to the resolved permitted connection."""
        return self._inner.call(self._resolve(connection), tool, value, deadline_s=deadline_s)
