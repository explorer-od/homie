"""Connects the ports the engine works through to their real adapters."""

import sys
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from harness.adapters.adk.engine import AdkEngine
from harness.adapters.mcp_client.client import McpTools
from harness.app.engine_settings import EngineSettings
from harness.gate.gate import ToolEffect
from harness.ports.engine import EnginePort
from harness.ports.tools import ToolPort

DEFAULT_REVIEWED_TOOLS: Mapping[tuple[str, str], ToolEffect] = MappingProxyType(
    {("shop", "price"): "looks"}
)
ENGINE_KINDS: Mapping[str, tuple[str, ...]] = {"adk": ("HOMIE_GOOGLE_PROJECT",)}


@dataclass(frozen=True)
class EngineLinks:
    """The engine and the tool connections, when the server has them."""

    engine: EnginePort | None = None
    tools: ToolPort | None = None
    reviewed_tools: Mapping[tuple[str, str], ToolEffect] = DEFAULT_REVIEWED_TOOLS


def build_links(settings: EngineSettings) -> EngineLinks:
    """Build the adapters the settings ask for."""
    servers = dict(settings.servers)
    engine = None
    if settings.kind == "adk":
        engine = AdkEngine.google(settings.model, settings.setting("HOMIE_GOOGLE_PROJECT"))
    return EngineLinks(engine, McpTools(servers) if servers else None)


def log_line(line: str) -> None:
    """The developer log: steps, decisions, sizes and costs, never words anyone said."""
    sys.stdout.write(f"ENGINE {line}\n")
    sys.stdout.flush()
