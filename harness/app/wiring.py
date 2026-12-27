"""Connects the ports the engine works through to their real adapters."""

import sys
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from harness.adapters.engine_metadata import (
    ADAPTER_ENGINE_FACTORIES,
    ADAPTER_ENGINE_KINDS,
    REVIEWED_ENDPOINT_TOOLS,
    EngineFactory,
)
from harness.adapters.mcp_client.client import McpTools
from harness.app.engine_settings import EngineSettings
from harness.gate.gate import ToolEffect
from harness.ports.engine import EnginePort
from harness.ports.log import LogPort
from harness.ports.tools import ToolPort

EMPTY_REVIEWED_TOOLS: Mapping[tuple[str, str], ToolEffect] = MappingProxyType({})
ENGINE_KINDS: Mapping[str, tuple[str, ...]] = ADAPTER_ENGINE_KINDS
ENGINE_FACTORIES: Mapping[str, EngineFactory] = ADAPTER_ENGINE_FACTORIES


@dataclass(frozen=True)
class EngineLinks:
    """The engine, the tool connections and the log, when they aren't the usual ones."""

    engine: EnginePort | None = None
    tools: ToolPort | None = None
    reviewed_tools: Mapping[tuple[str, str], ToolEffect] = EMPTY_REVIEWED_TOOLS
    log: LogPort | None = None


def build_links(
    settings: EngineSettings,
    *,
    endpoint_policies: Mapping[tuple[str, str], ToolEffect] | None = None,
    engine_factories: Mapping[str, EngineFactory] | None = None,
) -> EngineLinks:
    """Build the adapters the settings ask for, binding trust to reviewed endpoint digests."""
    servers = dict(settings.servers)
    factories = ENGINE_FACTORIES if engine_factories is None else engine_factories
    factory = factories.get(settings.kind)
    engine = None if factory is None else factory(settings.model, dict(settings.own))
    if not servers:
        return EngineLinks(engine=engine)
    policies = REVIEWED_ENDPOINT_TOOLS if endpoint_policies is None else endpoint_policies
    tools = McpTools(servers)
    reviewed: dict[tuple[str, str], ToolEffect] = {}
    for conn in servers:
        digest = tools.target_digest(conn, deadline_s=1.0)
        for (policy_digest, tool_name), effect in policies.items():
            if policy_digest == digest:
                reviewed[(conn, tool_name)] = effect
    return EngineLinks(engine=engine, tools=tools, reviewed_tools=MappingProxyType(reviewed))


def log_line(line: str) -> None:
    """The developer log: steps, decisions, sizes and costs, never words anyone said."""
    sys.stdout.write(f"ENGINE {line}\n")
    sys.stdout.flush()
