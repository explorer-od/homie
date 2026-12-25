"""Tests for harness/registry (REG-1 through REG-5)."""

from typing import Literal

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry


def _make_item(
    item_id: str = "demo.tool",
    *,
    kind: Literal["skill", "guide", "mcp", "pack", "part"] = "skill",
    title: str = "Demo Tool",
    needs_parts: list[Literal["mic", "speaker", "screen", "light", "button", "buzzer"]]
    | None = None,
) -> Item:
    return Item(
        format="homie.item/1",
        id=item_id,
        kind=kind,
        version="1.0.0",
        title=title,
        needs_parts=needs_parts or ["mic"],
    )


def _setup() -> tuple[Registry, RecordsService]:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    return Registry(records), records


def test_reg1_new_item_is_off_until_owner_switches_it_on() -> None:
    registry, _ = _setup()
    item = _make_item()
    digest = registry.install("home-alpha", item)
    assert digest
    assert not registry.is_enabled("home-alpha", "demo.tool")
    assert not registry.is_enabled("home-beta", "demo.tool")
    assert registry.switch_on("home-alpha", "demo.tool")
    assert registry.is_enabled("home-alpha", "demo.tool")
    assert not registry.is_enabled("home-beta", "demo.tool")
    assert registry.switch_off("home-alpha", "demo.tool")
    assert not registry.is_enabled("home-alpha", "demo.tool")
    assert not registry.switch_on("home-alpha", "missing")
    assert not registry.switch_off("home-alpha", "missing")


def test_reg2_changed_item_switches_off_automatically() -> None:
    registry, _ = _setup()
    original = _make_item(title="Original")
    registry.install("home-alpha", original)
    registry.switch_on("home-alpha", "demo.tool")
    assert registry.verify_integrity("home-alpha", original)
    assert registry.is_enabled("home-alpha", "demo.tool")

    tampered = _make_item(title="Tampered")
    assert not registry.verify_integrity("home-alpha", tampered)
    assert not registry.is_enabled("home-alpha", "demo.tool")
    assert not registry.verify_integrity("home-alpha", _make_item("unknown"))


def test_reg3_mcp_server_tools_start_as_ask_each_time() -> None:
    registry, _ = _setup()
    skill = _make_item("demo.skill", kind="skill")
    mcp = _make_item("demo.mcp", kind="mcp")
    registry.install("home-alpha", skill)
    registry.install("home-alpha", mcp)
    assert not registry.requires_ask("home-alpha", "demo.skill")
    assert registry.requires_ask("home-alpha", "demo.mcp")
    assert not registry.requires_ask("home-alpha", "missing")


def test_reg4_removing_an_item_keeps_the_homes_data() -> None:
    registry, records = _setup()
    item = _make_item()
    registry.install("home-alpha", item)
    registry.switch_on("home-alpha", "demo.tool")
    records.add("home-alpha", "c1", "keep-this", dedupe=False, receipt_id="r1")

    assert registry.remove("home-alpha", "demo.tool")
    assert not registry.remove("home-alpha", "demo.tool")
    assert registry.find("home-alpha", "demo.tool") is None
    assert [e.value for e in records.read("home-alpha", "c1")] == ["keep-this"]


def test_reg5_ability_offered_only_when_patch_has_required_parts() -> None:
    registry, _ = _setup()
    screen_item = _make_item("demo.screen", needs_parts=["mic", "screen"])
    registry.install("home-alpha", screen_item)
    registry.switch_on("home-alpha", "demo.screen")

    assert registry.offered_on("home-alpha", ("mic", "light")) == []
    assert [i.id for i in registry.offered_on("home-alpha", ("mic", "screen", "light"))] == [
        "demo.screen"
    ]
    assert registry.offered_on("home-beta", ("mic", "screen")) == []
