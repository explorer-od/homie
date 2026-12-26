"""Connects the ports the engine works through to their real adapters."""

import sys
from dataclasses import dataclass

from harness.adapters.adk.engine import AdkEngine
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
    engine = None
    if settings.kind == "adk":
        engine = AdkEngine.google(settings.model, settings.project)
    return EngineLinks(engine, McpTools(servers) if servers else None)


def log_line(line: str) -> None:
    """The developer log: steps, decisions, sizes and costs, never words anyone said."""
    sys.stdout.write(f"ENGINE {line}\n")
    sys.stdout.flush()
