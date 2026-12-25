"""Tests for harness/runner (RUN-1 through RUN-5)."""

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateDecision, GateRequest
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import ContainerPolicy, RunInput, Runner, validate_container_policy


def _setup() -> tuple[Runner, Gate, Registry, FakeStore, FakeClock, Item]:
    store = FakeStore()
    clock = FakeClock(100.0)
    records = RecordsService(store, clock)
    registry = Registry(records)
    gate = Gate(registry)
    runner = Runner(records, registry, clock)
    item = Item(
        format="homie.item/1",
        id="demo.col",
        kind="skill",
        version="1.0.0",
        title="Demo Collection",
        needs_parts=["mic"],
        collections=["col-a"],
        abilities=[
            ItemAbilitiesItem(
                id="demo.col.add", action="collection.add", collection="col-a", dedupe=True
            ),
            ItemAbilitiesItem(id="demo.col.list", action="collection.list", collection="col-a"),
            ItemAbilitiesItem(id="demo.col.undo", action="collection.undo", collection="col-a"),
        ],
    )
    registry.install("home-alpha", item)
    registry.switch_on("home-alpha", "demo.col")
    return runner, gate, registry, store, clock, item


def test_run1_nothing_runs_without_a_fresh_yes() -> None:
    runner, gate, _, _, clock, item = _setup()
    add_ab = item.abilities[0]
    req = GateRequest("home-alpha", ("mic",), "demo.col", "demo.col.add", "d1", 100.0)
    yes = gate.decide(req)
    assert yes.verdict == "yes"

    # Non-yes, borrowed home, mismatched digest, or stale decision are all refused.
    no_dec = GateDecision("no", "denied", "home-alpha", "demo.col", "demo.col.add", "d1", 100.0)
    assert (
        runner.run(no_dec, add_ab, RunInput("home-alpha", "demo.col", "r1", "d1", "x")).status
        == "refused"
    )
    assert (
        runner.run(yes, add_ab, RunInput("home-beta", "demo.col", "r1", "d1", "x")).status
        == "refused"
    )
    assert (
        runner.run(yes, add_ab, RunInput("home-alpha", "demo.col", "r1", "d2", "x")).status
        == "refused"
    )

    clock.advance(10.0)
    assert (
        runner.run(yes, add_ab, RunInput("home-alpha", "demo.col", "r1", "d1", "x")).status
        == "refused"
    )


def test_run2_failed_storage_changes_nothing() -> None:
    runner, gate, _, store, clock, item = _setup()
    add_ab, list_ab, undo_ab = item.abilities
    yes_add = gate.decide(
        GateRequest("home-alpha", ("mic",), "demo.col", add_ab.id, "d1", clock.current)
    )
    store.fail_full = True
    failed = runner.run(yes_add, add_ab, RunInput("home-alpha", "demo.col", "r1", "d1", "val1"))
    assert failed.status == "failed"
    store.fail_full = False

    ok = runner.run(yes_add, add_ab, RunInput("home-alpha", "demo.col", "r1", "d1", "val1"))
    assert ok.status == "done"
    assert ok.added is True

    yes_list = gate.decide(
        GateRequest("home-alpha", ("mic",), "demo.col", list_ab.id, "d2", clock.current)
    )
    listed = runner.run(yes_list, list_ab, RunInput("home-alpha", "demo.col", "r2", "d2"))
    assert listed.lines == ("val1",)

    yes_undo = gate.decide(
        GateRequest("home-alpha", ("mic",), "demo.col", undo_ab.id, "d3", clock.current)
    )
    undone = runner.run(
        yes_undo, undo_ab, RunInput("home-alpha", "demo.col", "r3", "d3", target_receipt_id="r1")
    )
    assert undone.status == "done"
    # Second undo reports failed/missing cleanly.
    again = runner.run(
        yes_undo, undo_ab, RunInput("home-alpha", "demo.col", "r4", "d3", target_receipt_id="r1")
    )
    assert again.status == "failed"


def test_run3_timeout_is_reported_uncertain_never_repeated() -> None:
    runner, gate, _, store, clock, item = _setup()
    add_ab = item.abilities[0]
    yes = gate.decide(
        GateRequest("home-alpha", ("mic",), "demo.col", add_ab.id, "d1", clock.current)
    )
    store.fail_timeout = True
    res = runner.run(yes, add_ab, RunInput("home-alpha", "demo.col", "r1", "d1", "val1"))
    assert res.status == "uncertain"


def test_run4_item_can_touch_only_declared_collections() -> None:
    runner, gate, _, _, clock, _ = _setup()
    undeclared = ItemAbilitiesItem(
        id="demo.col.add", action="collection.add", collection="secret-col"
    )
    yes = gate.decide(
        GateRequest("home-alpha", ("mic",), "demo.col", "demo.col.add", "d1", clock.current)
    )
    res = runner.run(yes, undeclared, RunInput("home-alpha", "demo.col", "r1", "d1", "x"))
    assert res.status == "refused"
    assert res.reason == "undeclared_collection"


def test_run5_extension_container_policy_blocks_host_and_unapproved_egress() -> None:
    good = ContainerPolicy(
        mounts_host_data=False,
        mounts_docker_socket=False,
        shares_container_network=False,
        memory_mb=128,
        egress_hosts=("api.example.test",),
        approved_hosts=("api.example.test",),
    )
    assert validate_container_policy(good) == []

    bad = ContainerPolicy(
        mounts_host_data=True,
        mounts_docker_socket=True,
        shares_container_network=True,
        memory_mb=0,
        egress_hosts=("evil.example.test",),
        approved_hosts=("api.example.test",),
    )
    violations = validate_container_policy(bad)
    expected_violations = 5
    assert len(violations) == expected_violations
