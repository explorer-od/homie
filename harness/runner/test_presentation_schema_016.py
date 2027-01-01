"""Tests for server-validated approval presentation_schema extraction and enforcement (016 R6)."""

from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.gate.gate import Gate
from harness.gate.wider import PatchOwners
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.storage import FakeStore
from harness.ports.tools import FakeTools
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_asking import approval_for, value_matches_schema, waiting_for
from harness.runner.job_record import Job
from harness.runner.job_types import Choice, JobParts, JobRequest
from harness.runner.jobs import JobConfig, Jobs, ReplyOptions
from harness.runner.runner import Runner


def _garden_item() -> tuple[Item, ItemAbilitiesItem]:
    ability = ItemAbilitiesItem.model_validate(
        {
            "id": "garden.water",
            "action": "tool.call",
            "connection": "garden_mcp",
            "tool": "water_zone",
            "about": "home",
            "effect": "changes",
            "leaves": "yes",
            "undo": "no",
            "receiver": "Garden Hub",
            "presentation_schema": {
                "zone": "string",
                "duration_s": "number",
                "bad_type": "invalid",
                "": "string",
            },
        }
    )
    item = Item(
        format="homie.item/1",
        id="garden.ctrl",
        kind="mcp",
        version="1.0.0",
        title="Garden",
        abilities=[ability],
    )
    return item, ability


def test_run_016_approval_carries_validated_presentation_schema_from_ability() -> None:
    """016 R6: Server extracts only valid typed fields from ability manifest onto Approval."""
    item, ability = _garden_item()
    job = Job(
        job_id="job-1",
        home_id="home-1",
        patch_id="patch-1",
        patch_parts=("mic",),
        request_id="req-1",
        language="en",
        text="water balcony",
        created_at=100.0,
        profile="default",
    )
    waiting = waiting_for(
        Choice(item, ability),
        '{"zone":"balcony","duration_s":60}',
        approval_id="a1",
        digests=("d", "", ""),
        expires_at=200.0,
    )
    assert waiting.presentation_schema == {"zone": "string", "duration_s": "number"}
    approval = approval_for(job, waiting)
    assert approval.model_dump()["presentation_schema"] == {
        "zone": "string",
        "duration_s": "number",
    }
    assert value_matches_schema("plain text", {})
    assert not value_matches_schema("[]", {"zone": "string"})
    assert value_matches_schema(
        '{"ok":true,"tags":[],"meta":{}}',
        {
            "ok": "boolean",
            "tags": "array",
            "meta": "object",
        },
    )


def test_run_016_server_refuses_schema_mismatch_before_executing_tool() -> None:
    """016 R6: Approving malformed, missing, or wrong-type details never executes the tool."""
    item, _ability = _garden_item()
    huge_int = '{"zone":"balcony","duration_s":' + ("9" * 400) + "}"
    for bad_value in (
        "{broken JSON",
        '{"zone":"balcony"}',
        '{"zone":"balcony","duration_s":"60"}',
        huge_int,
    ):
        clock = FakeClock(1000.0)
        records = RecordsService(FakeStore(), clock)
        registry = Registry(records)
        registry.install("home-1", item)
        registry.switch_on("home-1", item.id)
        tools = FakeTools()
        tools.replies[("garden_mcp", "water_zone")] = "watered"
        engine = FakeEngine()
        engine.script = [[("garden.water", bad_value)], "Done."]
        gate = Gate(registry, reviewed_tools={("garden_mcp", "water_zone"): "changes"})
        runner = Runner(records, registry, clock, tools=tools)
        jobs = Jobs(JobParts(records, registry, gate, runner, engine, clock), JobConfig())
        out = jobs.start(JobRequest("home-1", "p1", ("mic", "speaker"), "r1", "en", "water"))
        assert out.status == "waiting"
        [asked] = jobs.pending("home-1")
        jobs.answer("home-1", asked.approval_id, yes=True)
        assert tools.calls == []


def test_run_016_always_approval_still_blocks_second_call_missing_required_field() -> None:
    """016 R6: A wider 'always' grant still enforces presentation_schema on every later call."""
    clock = FakeClock(1000.0)
    records = RecordsService(FakeStore(), clock)
    registry = Registry(records)
    tools = FakeTools()
    tools.replies[("garden_mcp", "water_zone")] = "watered"
    engine = FakeEngine()
    engine.script = [[("garden.water", '{"zone":"balcony","duration_s":60}')], "Done 1."]
    gate = Gate(registry, reviewed_tools={("garden_mcp", "water_zone"): "looks"})
    look_ability = ItemAbilitiesItem.model_validate(
        {
            "id": "garden.water",
            "action": "tool.call",
            "connection": "garden_mcp",
            "tool": "water_zone",
            "about": "home",
            "effect": "looks",
            "leaves": "yes",
            "undo": "yes",
            "receiver": "Garden Hub",
            "presentation_schema": {"zone": "string", "duration_s": "number"},
        }
    )
    registry.install(
        "home-1",
        Item(
            format="homie.item/1",
            id="garden.ctrl",
            kind="mcp",
            version="1.0.0",
            title="Garden",
            abilities=[look_ability],
        ),
    )
    registry.switch_on("home-1", "garden.ctrl")
    runner = Runner(records, registry, clock, tools=tools)
    owners = PatchOwners(personal=False, people=("asha",), admin="asha")
    parts = JobParts(
        records, registry, gate, runner, engine, clock, patch_owners=lambda _h, _p: owners
    )
    jobs = Jobs(parts, JobConfig())
    out1 = jobs.start(JobRequest("home-1", "p1", ("mic", "speaker"), "r1", "en", "water 1"))
    assert out1.status == "waiting"
    [asked] = jobs.pending("home-1")
    jobs.answer(
        "home-1",
        asked.approval_id,
        yes=True,
        reply=ReplyOptions(person="asha", lasts="always"),
    )
    assert len(tools.calls) == 1
    assert len(jobs.grants("home-1")) == 1

    # Second call uses the active 'always' grant (does not pause to ask), but omits 'duration_s'.
    engine.script = [[("garden.water", '{"zone":"balcony"}')], "Done 2."]
    out2 = jobs.start(JobRequest("home-1", "p1", ("mic", "speaker"), "r2", "en", "water 2"))
    assert out2.status == "finished"
    assert len(tools.calls) == 1
