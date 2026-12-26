"""Tests for harness/registry (REG-1 through REG-5)."""

from collections.abc import Callable
from typing import Literal

import pytest

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
from harness.ports.storage import FakeStore, PutIfRequest
from harness.records.service import RecordsService
from harness.registry.registry import Registry


def _make_item(
    item_id: str = "demo.tool",
    *,
    kind: Literal["skill", "guide", "mcp", "pack", "part"] = "skill",
    title: str = "Demo Tool",
    needs_parts: list[str] | None = None,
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


def test_reg1_reg2_persistence_tamper_in_find_failed_save_and_two_homes() -> None:
    store = FakeStore()
    clock = FakeClock(100.0)
    records = RecordsService(store, clock)
    registry = Registry(records)

    alpha_item = _make_item("alpha.skill", needs_parts=["mic"])
    beta_item = _make_item("beta.mcp", kind="mcp", needs_parts=["mic", "screen"])
    registry.install("home-alpha", alpha_item)
    registry.install("home-beta", beta_item)
    # Disabled items must never appear in offered_on.
    assert registry.offered_on("home-alpha", ("mic", "screen")) == []

    # Failed save on switch_on must NOT leave the item enabled in memory.
    store.fail_full = True
    with pytest.raises(StorageFullError):
        registry.switch_on("home-alpha", "alpha.skill")
    store.fail_full = False
    assert not registry.is_enabled("home-alpha", "alpha.skill")

    assert registry.switch_on("home-alpha", "alpha.skill")
    assert registry.switch_on("home-beta", "beta.mcp")

    # Brand-new Registry (simulating restart) must reload both homes' items & states.
    restarted = Registry(records)
    assert restarted.is_enabled("home-alpha", "alpha.skill")
    assert not restarted.is_enabled("home-alpha", "beta.mcp")
    assert restarted.is_enabled("home-beta", "beta.mcp")
    assert restarted.requires_ask("home-beta", "beta.mcp")
    assert [i.id for i in restarted.offered_on("home-alpha", ("mic",))] == ["alpha.skill"]
    assert [i.id for i in restarted.offered_on("home-beta", ("mic", "screen"))] == ["beta.mcp"]

    # Tampering the stored record must cause find() to disable and refuse the item (REG-2).
    raw = records.get_kv("home-alpha", "registry", "alpha.skill")
    assert raw is not None
    records.put_kv("home-alpha", "registry", "alpha.skill", raw.replace("Demo Tool", "Hacked"))
    after_tamper = Registry(records)
    assert after_tamper.find("home-alpha", "alpha.skill") is None
    assert not after_tamper.is_enabled("home-alpha", "alpha.skill")

    records.delete_kv("home-alpha", "registry", "alpha.skill")
    assert Registry(records).find("home-alpha", "alpha.skill") is None


class _FailAtWriteStore(FakeStore):
    """FakeStore whose Nth key-value write (counted once armed) reports storage full."""

    def __init__(self) -> None:
        super().__init__()
        self.writes = 0
        self.fail_at: int | None = None

    def _tick(self) -> None:
        self.writes += 1
        if self.writes == self.fail_at:
            raise StorageFullError("storage is full")

    def put_kv(
        self, home_id: str, namespace: str, key: str, value: str, *, deadline_s: float
    ) -> None:
        self._tick()
        super().put_kv(home_id, namespace, key, value, deadline_s=deadline_s)

    def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
        self._tick()
        return super().put_kv_if(home_id, request, deadline_s=deadline_s)

    def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
        self._tick()
        return super().delete_kv(home_id, namespace, key, deadline_s=deadline_s)


_HOME = "home-alpha"
_IDS = ("kept.skill", "on.skill", "off.mcp", "new.skill")


def _prepared() -> tuple[Registry, RecordsService, _FailAtWriteStore]:
    store = _FailAtWriteStore()
    records = RecordsService(store, FakeClock(100.0))
    registry = Registry(records)
    registry.install(_HOME, _make_item("kept.skill"))
    registry.install(_HOME, _make_item("on.skill"))
    registry.switch_on(_HOME, "on.skill")
    registry.install(_HOME, _make_item("off.mcp", kind="mcp"))
    store.writes = 0
    return registry, records, store


def _observed(registry: Registry) -> list[tuple[str, bool, bool, bool]]:
    return [
        (
            item_id,
            registry.find(_HOME, item_id) is not None,
            registry.is_enabled(_HOME, item_id),
            registry.requires_ask(_HOME, item_id),
        )
        for item_id in _IDS
    ]


_OPERATIONS: dict[str, Callable[[Registry], object]] = {
    "install new": lambda r: r.install(_HOME, _make_item("new.skill")),
    "install again": lambda r: r.install(_HOME, _make_item("on.skill", title="Changed")),
    "switch on": lambda r: r.switch_on(_HOME, "kept.skill"),
    "switch off": lambda r: r.switch_off(_HOME, "on.skill"),
    "remove enabled": lambda r: r.remove(_HOME, "on.skill"),
    "remove disabled": lambda r: r.remove(_HOME, "off.mcp"),
}


def test_reg1_reg4_failed_write_at_any_step_changes_nothing_now_or_after_restart() -> None:
    for name, operation in _OPERATIONS.items():
        registry, records, store = _prepared()
        operation(registry)
        writes = store.writes
        assert _observed(Registry(records)) == _observed(registry), name
        for fail_at in range(1, writes + 1):
            registry, records, store = _prepared()
            before = _observed(registry)
            store.fail_at = fail_at
            with pytest.raises(StorageFullError):
                operation(registry)
            store.fail_at = None
            running = _observed(registry)
            restarted = _observed(Registry(records))
            assert (name, fail_at, running) == (name, fail_at, before)
            assert (name, fail_at, restarted) == (name, fail_at, before)
