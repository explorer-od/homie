"""Tool servers come from the settings, and only from them (APP-1)."""

import pytest

from harness.adapters.mcp_client.client import McpTools
from harness.app.engine_settings import EngineSettings, load_engine
from harness.app.keys import ConfigError
from harness.app.wiring import build_links

ON = {
    "HOMIE_ENGINE": "adk",
    "HOMIE_ENGINE_MODEL": "a-model",
    "HOMIE_GOOGLE_PROJECT": "a-project",
    "HOMIE_ENGINE_PRICE_IN": "1",
    "HOMIE_ENGINE_PRICE_OUT": "1",
}


def test_app1_tool_servers_are_named_in_the_settings() -> None:
    named = "shop=http://shop:8000/mcp, other=https://example.invalid/mcp"
    settings = load_engine(ON | {"HOMIE_MCP_SERVERS": named})
    assert settings.servers == (
        ("shop", "http://shop:8000/mcp"),
        ("other", "https://example.invalid/mcp"),
    )
    assert load_engine(ON).servers == ()
    for bad in ("shop", "=http://x", "shop=file:///etc/passwd"):
        with pytest.raises(ConfigError, match="HOMIE_MCP_SERVERS"):
            load_engine(ON | {"HOMIE_MCP_SERVERS": bad})


def test_app1_a_tool_connection_is_built_only_when_one_is_named() -> None:
    assert build_links(EngineSettings()).tools is None
    links = build_links(EngineSettings(servers=(("shop", "http://shop:8000/mcp"),)))
    assert isinstance(links.tools, McpTools)
