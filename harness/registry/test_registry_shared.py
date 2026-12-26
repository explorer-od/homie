"""Tests for harness/registry when several registries share one store (REG-1, REG-4)."""

import threading
import time

from contracts.generated.homie_item_1 import Item
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry

_ALPHA = "home-alpha"
_BETA = "home-beta"


def _item(item_id: str) -> Item:
    return Item(
        format="homie.item/1",
        id=item_id,
        kind="skill",
        version="1.0.0",
        title="Demo Tool",
        needs_parts=["mic"],
    )


def _installed(registry: Registry, home_id: str, item_ids: list[str]) -> list[str]:
    return [item_id for item_id in item_ids if registry.find(home_id, item_id) is not None]


class _SlowIndexStore(FakeStore):
    """FakeStore that pauses after each index read, so unserialized writers interleave."""

    def get_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> str | None:
        value = super().get_kv(home_id, namespace, key, deadline_s=deadline_s)
        if namespace == "registry_index":
            time.sleep(0.002)
        return value


def test_reg1_two_registries_opened_before_installing_keep_both_items() -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    first = Registry(records)
    second = Registry(records)
    first.install(_BETA, _item("beta.skill"))
    assert first.find(_ALPHA, "first.skill") is None
    assert second.find(_ALPHA, "second.skill") is None

    first.install(_ALPHA, _item("first.skill"))
    second.install(_ALPHA, _item("second.skill"))

    both = ["first.skill", "second.skill"]
    assert _installed(first, _ALPHA, both) == both
    assert _installed(second, _ALPHA, both) == both
    restarted = Registry(records)
    assert _installed(restarted, _ALPHA, both) == both
    assert _installed(restarted, _BETA, ["beta.skill", *both]) == ["beta.skill"]
    assert _installed(second, _BETA, ["beta.skill", *both]) == ["beta.skill"]


def test_reg4_removal_and_switching_by_one_registry_are_seen_by_the_other() -> None:
    records = RecordsService(FakeStore(), FakeClock(100.0))
    first = Registry(records)
    second = Registry(records)
    first.install(_ALPHA, _item("gone.skill"))
    first.install(_ALPHA, _item("kept.skill"))
    first.install(_BETA, _item("gone.skill"))
    assert second.find(_ALPHA, "gone.skill") is not None

    assert second.remove(_ALPHA, "gone.skill")
    assert second.switch_on(_ALPHA, "kept.skill")

    assert first.find(_ALPHA, "gone.skill") is None
    assert not first.remove(_ALPHA, "gone.skill")
    assert first.is_enabled(_ALPHA, "kept.skill")
    assert [i.id for i in first.offered_on(_ALPHA, ("mic",))] == ["kept.skill"]
    first.install(_ALPHA, _item("later.skill"))
    expected = ["kept.skill", "later.skill"]
    assert _installed(second, _ALPHA, ["gone.skill", *expected]) == expected
    assert _installed(Registry(records), _ALPHA, ["gone.skill", *expected]) == expected
    assert _installed(Registry(records), _BETA, ["gone.skill"]) == ["gone.skill"]


def test_reg1_registries_installing_from_two_threads_at_once_lose_nothing() -> None:
    records = RecordsService(_SlowIndexStore(), FakeClock(100.0))
    registries = [Registry(records), Registry(records)]
    for registry in registries:
        assert registry.find(_ALPHA, "none") is None
    rounds = 5
    ready = threading.Barrier(len(registries))

    def install_all(index: int) -> None:
        ready.wait()
        for round_no in range(rounds):
            registries[index].install(_ALPHA, _item(f"writer{index}.round{round_no}"))

    threads = [threading.Thread(target=install_all, args=(idx,)) for idx in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    expected = [f"writer{idx}.round{n}" for idx in range(2) for n in range(rounds)]
    for registry in [*registries, Registry(records)]:
        assert _installed(registry, _ALPHA, expected) == expected
    assert _installed(Registry(records), _BETA, expected) == []
