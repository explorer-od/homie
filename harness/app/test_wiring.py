"""Tool servers come from the settings, and only from them (APP-1)."""

import subprocess
import sys

import pytest

from harness.adapters.mcp_client.client import McpTools
from harness.app import wiring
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
    settings = load_engine(ON | {"HOMIE_MCP_SERVERS": named}, kinds=wiring.ENGINE_KINDS)
    assert settings.servers == (
        ("shop", "http://shop:8000/mcp"),
        ("other", "https://example.invalid/mcp"),
    )
    assert load_engine(ON, kinds=wiring.ENGINE_KINDS).servers == ()
    for bad in ("shop", "=http://x", "shop=file:///etc/passwd"):
        with pytest.raises(ConfigError, match="HOMIE_MCP_SERVERS"):
            load_engine(ON | {"HOMIE_MCP_SERVERS": bad}, kinds=wiring.ENGINE_KINDS)


def test_app1_a_tool_connection_is_built_only_when_one_is_named() -> None:
    assert build_links(EngineSettings()).tools is None
    links = build_links(EngineSettings(servers=(("shop", "http://shop:8000/mcp"),)))
    assert isinstance(links.tools, McpTools)


@pytest.mark.parametrize(
    "bad",
    [
        "shop=https://first.invalid/mcp,shop=https://second.invalid/mcp",
        "shop=http://",
        "shop=http:///mcp",
        "shop =http://shop:8000/mcp",
        "shop=http://user:secret@host.invalid/mcp",
        "shop=http://host.invalid/mcp?api_key=secret",
        "shop=http://host.invalid/mcp#secret",
        "shop=http://host.invalid:port/mcp",
        "shop=http://host .invalid/mcp",
    ],
)
def test_app1_a_tool_server_setting_that_could_mislead_or_leak_stops_the_start(bad: str) -> None:
    with pytest.raises(ConfigError, match="HOMIE_MCP_SERVERS") as error:
        load_engine(ON | {"HOMIE_MCP_SERVERS": bad}, kinds=wiring.ENGINE_KINDS)
    assert "secret" not in str(error.value)


def test_app1_tool_servers_are_checked_even_while_the_engine_is_off() -> None:
    with pytest.raises(ConfigError, match="HOMIE_MCP_SERVERS"):
        load_engine({"HOMIE_MCP_SERVERS": "not-a-url"})
    assert load_engine({"HOMIE_MCP_SERVERS": "shop=http://shop:8000/mcp"}).servers == ()


def test_app1_wiring_fresh_process() -> None:
    """Passing registered kinds from wiring yields identical servers regardless of import order."""
    script = (
        "from harness.app import wiring\n"
        "from harness.app.engine_settings import load_engine\n"
        "assert hasattr(wiring, 'ENGINE_KINDS')\n"
        "env = {\n"
        "  'HOMIE_ENGINE': 'adk',\n"
        "  'HOMIE_ENGINE_MODEL': 'a-model',\n"
        "  'HOMIE_GOOGLE_PROJECT': 'a-project',\n"
        "  'HOMIE_ENGINE_PRICE_IN': '1',\n"
        "  'HOMIE_ENGINE_PRICE_OUT': '1',\n"
        "  'HOMIE_MCP_SERVERS': 'shop=http://shop:8000/mcp',\n"
        "}\n"
        "before = load_engine(env, kinds=wiring.ENGINE_KINDS)\n"
        "from harness.app import settings\n"
        "after = load_engine(env, kinds=settings.ENGINE_KINDS)\n"
        "assert before.servers == after.servers == (('shop', 'http://shop:8000/mcp'),)\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, check=False
    )
    assert res.returncode == 0, res.stderr
