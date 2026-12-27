"""Tool servers come from the settings, and only from them (APP-1)."""

import subprocess
import sys

import pytest

from contracts.generated.homie_item_1 import Item
from harness.adapters.mcp_client.client import McpTools
from harness.app import wiring
from harness.app.engine_settings import EngineSettings, load_engine
from harness.app.keys import ConfigError
from harness.app.wiring import build_links
from harness.gate.gate import Gate, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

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


def test_app1_rebound_alias_requires_new_review() -> None:
    """Trusted tool classification follows the reviewed destination digest, never the alias."""
    item = Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "demo.shop",
            "kind": "skill",
            "version": "1",
            "title": "Demo shop",
            "abilities": [
                {
                    "id": "demo.shop.price",
                    "action": "tool.call",
                    "connection": "shop",
                    "tool": "price",
                    "about": "home",
                    "effect": "looks",
                    "leaves": "no",
                }
            ],
        }
    )
    registry = Registry(RecordsService(FakeStore(), FakeClock(100.0)))
    registry.install("h1", item)
    assert registry.switch_on("h1", item.id)
    req = GateRequest(
        home_id="h1",
        patch_parts=(),
        item_id=item.id,
        ability_id="demo.shop.price",
        payload_digest=compute_payload_digest(item.id, "demo.shop.price"),
        now_s=1.0,
        private=False,
        after_outside_text=False,
    )

    assert dict(build_links(EngineSettings()).reviewed_tools) == {}

    original = build_links(
        load_engine(
            ON | {"HOMIE_MCP_SERVERS": "shop=http://shop:8000/mcp"}, kinds=wiring.ENGINE_KINDS
        )
    )
    restarted = build_links(
        load_engine(
            ON | {"HOMIE_MCP_SERVERS": "shop=http://shop:8000/mcp"}, kinds=wiring.ENGINE_KINDS
        )
    )
    rebound = build_links(
        load_engine(
            ON | {"HOMIE_MCP_SERVERS": "shop=https://different.invalid/mcp"},
            kinds=wiring.ENGINE_KINDS,
        )
    )

    for links in (original, restarted):
        decision = Gate(registry, reviewed_tools=links.reviewed_tools).decide(req)
        assert (decision.verdict, decision.reason) == ("yes", "allowed")
    decision_rebound = Gate(registry, reviewed_tools=rebound.reviewed_tools).decide(req)
    assert (decision_rebound.verdict, decision_rebound.reason) == ("no", "unclassified_tool")
