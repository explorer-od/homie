"""Tests for harness/runner (RUN-1 through RUN-5)."""

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate, GateDecision, GateRequest, compute_payload_digest
from harness.ports.clock import FakeClock
from harness.ports.errors import PortTimeoutError
from harness.ports.storage import (
    AppendRequest,
    FakeStore,
    StoredEntry,
    UndoOutcome,
    WriteOutcome,
)
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import ContainerPolicy, RunInput, Runner, validate_container_policy


def _gate_req(
    home_id: str,
    ability_id: str,
    now_s: float,
    *,
    value: str = "",
    target_receipt_id: str = "",
) -> tuple[GateRequest, str]:
    item_id = "demo.col"
    digest = compute_payload_digest(item_id, ability_id, value, target_receipt_id)
    req = GateRequest(
        home_id,
        ("mic",),
        item_id,
        ability_id,
        digest,
        now_s,
        private=False,
        after_outside_text=False,
    )
    return req, digest


def _setup() -> tuple[Runner, Gate, Registry, FakeStore, FakeClock, Item, RecordsService]:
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
    for home in ("home-alpha", "home-beta"):
        registry.install(home, item)
        registry.switch_on(home, "demo.col")
    return runner, gate, registry, store, clock, item, records


def test_run1_nothing_runs_without_a_fresh_yes() -> None:
    runner, gate, _, _, clock, item, _ = _setup()
    add_ab, list_ab, _ = item.abilities
    req, digest = _gate_req("home-alpha", "demo.col.add", 100.0, value="approved")
    yes = gate.decide(req)
    assert yes.verdict == "yes"

    # Non-yes, borrowed home, borrowed ability, tampered value, or stale decision are all refused.
    no_dec = GateDecision("no", "denied", "home-alpha", "demo.col", "demo.col.add", digest, 100.0)
    bad_runs = [
        (no_dec, add_ab, RunInput("home-alpha", "demo.col", "r1", digest, "approved")),
        (yes, add_ab, RunInput("home-beta", "demo.col", "r1", digest, "approved")),
        (yes, list_ab, RunInput("home-alpha", "demo.col", "r1", digest, "approved")),
        (yes, add_ab, RunInput("home-alpha", "demo.col", "r1", digest, "TAMPERED")),
    ]
    for dec, ab, inp in bad_runs:
        assert runner.run(dec, ab, inp).status == "refused"

    # Single-use decision: first run succeeds, replay with same decision is refused.
    assert (
        runner.run(yes, add_ab, RunInput("home-alpha", "demo.col", "r1", digest, "approved")).status
        == "done"
    )
    assert (
        runner.run(yes, add_ab, RunInput("home-alpha", "demo.col", "r2", digest, "approved")).status
        == "refused"
    )

    # Stale decision is refused.
    fresh_req, d2 = _gate_req("home-alpha", "demo.col.add", 100.0, value="late")
    stale = gate.decide(fresh_req)
    clock.advance(10.0)
    assert (
        runner.run(stale, add_ab, RunInput("home-alpha", "demo.col", "r3", d2, "late")).status
        == "refused"
    )


def test_run2_failed_storage_changes_nothing() -> None:
    runner, gate, _, store, clock, item, _ = _setup()
    add_ab, list_ab, undo_ab = item.abilities
    req1, d1 = _gate_req("home-alpha", add_ab.id, clock.current, value="val1")
    store.fail_full = True
    failed = runner.run(
        gate.decide(req1),
        add_ab,
        RunInput("home-alpha", "demo.col", "r1", d1, "val1", patch_id="p1"),
    )
    assert failed.status == "failed"
    store.fail_full = False

    # Two patches sending the same request_id ("r1") must NOT collide.
    ok1 = runner.run(
        gate.decide(req1),
        add_ab,
        RunInput("home-alpha", "demo.col", "r1", d1, "val1", patch_id="p1"),
    )
    req2, d2 = _gate_req("home-alpha", add_ab.id, clock.current, value="val2")
    ok2 = runner.run(
        gate.decide(req2),
        add_ab,
        RunInput("home-alpha", "demo.col", "r1", d2, "val2", patch_id="p2"),
    )
    assert ok1.added is True
    assert ok2.added is True
    assert ok1.receipt_id != ok2.receipt_id

    lreq, dl = _gate_req("home-alpha", list_ab.id, clock.current)
    listed = runner.run(gate.decide(lreq), list_ab, RunInput("home-alpha", "demo.col", "r2", dl))
    assert listed.lines == ("val1", "val2")

    ureq, du = _gate_req("home-alpha", undo_ab.id, clock.current, target_receipt_id=ok1.receipt_id)
    undone = runner.run(
        gate.decide(ureq),
        undo_ab,
        RunInput("home-alpha", "demo.col", "r3", du, target_receipt_id=ok1.receipt_id),
    )
    assert undone.status == "done"
    again = runner.run(
        gate.decide(ureq),
        undo_ab,
        RunInput("home-alpha", "demo.col", "r4", du, target_receipt_id=ok1.receipt_id),
    )
    assert again.status == "failed"


def test_run3_timeout_is_reported_uncertain_never_repeated() -> None:
    class CountingStore(FakeStore):
        def __init__(self) -> None:
            super().__init__()
            self.append_calls = 0

        def append_entry(
            self, home_id: str, request: AppendRequest, *, deadline_s: float
        ) -> WriteOutcome:
            self.append_calls += 1
            raise PortTimeoutError(
                f"write timed out ({home_id}, {request.collection}, {deadline_s})"
            )

    store = CountingStore()
    clock = FakeClock(100.0)
    records = RecordsService(store, clock)
    registry = Registry(records)
    gate = Gate(registry)
    runner = Runner(records, registry, clock)
    item = _setup()[5]
    registry.install("home-alpha", item)
    registry.switch_on("home-alpha", "demo.col")
    add_ab = item.abilities[0]
    req, d1 = _gate_req("home-alpha", add_ab.id, clock.current, value="val1")
    res = runner.run(
        gate.decide(req),
        add_ab,
        RunInput("home-alpha", "demo.col", "r1", d1, "val1", patch_id="p1"),
    )
    assert res.status == "uncertain"
    assert store.append_calls == 1


def test_run4_item_can_touch_only_declared_collections() -> None:
    runner, gate, registry, _, clock, item, records = _setup()
    add_ab, _, undo_ab = item.abilities
    undeclared = ItemAbilitiesItem(id="demo.col.add", action="collection.add", collection="secret")
    req, d1 = _gate_req("home-alpha", "demo.col.add", clock.current, value="x")
    res = runner.run(
        gate.decide(req), undeclared, RunInput("home-alpha", "demo.col", "r1", d1, "x")
    )
    assert res.status == "refused"
    assert res.reason == "undeclared_collection"

    # Cross-collection undo must be refused: demo.col (col-a) cannot undo an entry in col-other.
    other = records.add("home-alpha", "col-other", "private-other", dedupe=False, receipt_id="or1")
    ureq, du = _gate_req(
        "home-alpha", undo_ab.id, clock.current, target_receipt_id=other.receipt_id
    )
    cross_undo = runner.run(
        gate.decide(ureq),
        undo_ab,
        RunInput("home-alpha", "demo.col", "r2", du, target_receipt_id=other.receipt_id),
    )
    assert cross_undo.status == "failed"
    assert cross_undo.reason == "wrong_collection"

    # Interleave home-beta and verify disabled item is refused even with a valid decision.
    breq, db = _gate_req("home-beta", add_ab.id, clock.current, value="beta-only")
    b_dec = gate.decide(breq)
    registry.switch_off("home-beta", "demo.col")
    assert (
        runner.run(b_dec, add_ab, RunInput("home-beta", "demo.col", "rb", db, "beta-only")).status
        == "refused"
    )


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


class _SpyRecords(RecordsService):
    """Records service that counts every collection call the runner makes."""

    def __init__(self, store: FakeStore, clock: FakeClock) -> None:
        super().__init__(store, clock)
        self.collection_calls: list[str] = []

    def add(
        self, home_id: str, collection: str, value: str, *, dedupe: bool, receipt_id: str
    ) -> WriteOutcome:
        self.collection_calls.append("add")
        return super().add(home_id, collection, value, dedupe=dedupe, receipt_id=receipt_id)

    def read(self, home_id: str, collection: str) -> list[StoredEntry]:
        self.collection_calls.append("read")
        return super().read(home_id, collection)

    def undo(self, home_id: str, receipt_id: str, *, collection: str = "") -> UndoOutcome:
        self.collection_calls.append("undo")
        return super().undo(home_id, receipt_id, collection=collection)


def test_run1_changed_plan_is_refused_before_records_is_called() -> None:
    store = FakeStore()
    clock = FakeClock(100.0)
    records = _SpyRecords(store, clock)
    registry = Registry(records)
    gate = Gate(registry)
    runner = Runner(records, registry, clock)
    item = _setup()[5]
    registry.install("home-alpha", item)
    registry.switch_on("home-alpha", "demo.col")
    add_ab = item.abilities[0]

    # A stale or edited plan keeps the approved ability ID but changes what it does.
    changed_plans = [
        ItemAbilitiesItem(id=add_ab.id, action="collection.list", collection="col-a"),
        ItemAbilitiesItem(id=add_ab.id, action="collection.undo", collection="col-a"),
        ItemAbilitiesItem(id=add_ab.id, action="collection.add", collection="col-a", dedupe=False),
        ItemAbilitiesItem(id="demo.col.gone", action="collection.add", collection="col-a"),
    ]
    for plan_ability in changed_plans:
        req, digest = _gate_req("home-alpha", add_ab.id, clock.current, value="approved")
        decision = gate.decide(req)
        assert decision.verdict == "yes"
        res = runner.run(
            decision, plan_ability, RunInput("home-alpha", "demo.col", "r1", digest, "approved")
        )
        assert res.status == "refused"
        assert res.reason == "changed_ability"
    assert records.collection_calls == []

    # Reinstalling a changed item after the decision is refused too.
    req, digest = _gate_req("home-alpha", add_ab.id, clock.current, value="approved")
    decision = gate.decide(req)
    changed_item = item.model_copy(
        update={
            "version": "1.0.1",
            "abilities": [
                ItemAbilitiesItem(id=add_ab.id, action="collection.list", collection="col-a")
            ],
        }
    )
    registry.install("home-alpha", changed_item)
    res = runner.run(
        decision,
        changed_item.abilities[0],
        RunInput("home-alpha", "demo.col", "r1", digest, "approved"),
    )
    assert res.status == "refused"
    assert records.collection_calls == []


RECEIPT_LIMIT = 64  # homie.answer/1 receipt_id maxLength, and homie.request/1 request_id maxLength


def _answer_with(receipt_id: str) -> Answer:
    return Answer(format="homie.answer/1", request_id="a1", status="done", receipt_id=receipt_id)


def test_run3_receipts_fit_the_answer_at_the_longest_request_id() -> None:
    runner, gate, _, store, clock, item, _ = _setup()
    add_ab, list_ab, undo_ab = item.abilities
    longest = "r" * RECEIPT_LIMIT

    def add(value: str, patch_id: str) -> str:
        req, digest = _gate_req("home-alpha", add_ab.id, clock.current, value=value)
        res = runner.run(
            gate.decide(req),
            add_ab,
            RunInput("home-alpha", "demo.col", longest, digest, value, patch_id=patch_id),
        )
        assert res.status == "done"
        assert len(res.receipt_id) <= RECEIPT_LIMIT
        assert _answer_with(res.receipt_id).receipt_id == res.receipt_id
        return res.receipt_id

    first = add("shampoo", "patch-kitchen")
    # The same request again saves nothing new and gives the same receipt.
    assert add("shampoo", "patch-kitchen") == first
    # Another patch of the same home with the same request ID gets its own entry and receipt.
    second = add("soap", "patch-bathroom")
    assert second != first
    lreq, dl = _gate_req("home-alpha", list_ab.id, clock.current)
    listed = runner.run(gate.decide(lreq), list_ab, RunInput("home-alpha", "demo.col", "l1", dl))
    assert listed.lines == ("shampoo", "soap")
    saved_entries = 2
    assert len(store.list_entries("home-alpha", "col-a", deadline_s=1.0)) == saved_entries

    # Undo finds the entry from the public receipt alone.
    ureq, du = _gate_req("home-alpha", undo_ab.id, clock.current, target_receipt_id=first)
    undone = runner.run(
        gate.decide(ureq),
        undo_ab,
        RunInput("home-alpha", "demo.col", longest, du, target_receipt_id=first),
    )
    assert undone.status == "done"
    lreq2, dl2 = _gate_req("home-alpha", list_ab.id, clock.current)
    after = runner.run(gate.decide(lreq2), list_ab, RunInput("home-alpha", "demo.col", "l2", dl2))
    assert after.lines == ("soap",)
