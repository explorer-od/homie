"""Connects the ports the engine works through to their real adapters."""

from dataclasses import dataclass

from harness.adapters.mcp_client.client import McpTools
from harness.app.engine_settings import EngineSettings
from harness.ports.engine import EnginePort
from harness.ports.tools import ToolPort


@dataclass(frozen=True)
class EngineLinks:
    """The engine and the tool connections, when the server has them."""

    engine: EnginePort | None = None
    tools: ToolPort | None = None


def build_links(settings: EngineSettings) -> EngineLinks:
    """Build the adapters the settings ask for."""
    servers = dict(settings.servers)
    return EngineLinks(tools=McpTools(servers) if servers else None)
