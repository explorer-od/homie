"""Wires generic clock.* core actions and live due-schedule delivery (CLK-1..3)."""

from datetime import UTC, datetime
from functools import partial

from contracts.generated.homie_answer_1 import Answer
from harness.app.web_door import WebDoor
from harness.clock.scheduler import ClockScheduler
from harness.delivery.delivery import DeliveryTarget, deliver
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import ClockPort
from harness.records.service import RecordsService
from harness.runner.runner import Runner, RunResult


def _schedule(scheduler: ClockScheduler, home_id: str, value: str, patch_id: str) -> RunResult:
    item = scheduler.set(home_id, value, patch_id=patch_id)
    if item is None:
        return RunResult(status="failed", reason="invalid_schedule")
    return RunResult(status="done", reason="changed", receipt_id=item.schedule_id)


def _list(scheduler: ClockScheduler, home_id: str, _value: str, _patch_id: str) -> RunResult:
    rows = tuple(
        f"{item.label} ({datetime.fromtimestamp(item.due_at, tz=UTC).strftime('%H:%M UTC')})"
        for item in scheduler.list_active(home_id)
    )
    return RunResult(status="done", reason="listed", lines=rows)


def _cancel(scheduler: ClockScheduler, home_id: str, value: str, _patch_id: str) -> RunResult:
    removed = scheduler.cancel(home_id, value)
    if removed is None:
        return RunResult(status="failed", reason="missing")
    return RunResult(status="done", reason="removed", receipt_id=removed.schedule_id)


def run_clock_action(
    scheduler: ClockScheduler, action: str, home_id: str, value: str, patch_id: str = ""
) -> RunResult:
    """Execute one generic clock.* core action for ``home_id``."""
    if action == "clock.now":
        return RunResult(status="done", reason="time", lines=(scheduler.current_time(),))
    handlers = {"clock.schedule": _schedule, "clock.list": _list, "clock.cancel": _cancel}
    handler = handlers.get(action)
    if handler is None:
        return RunResult(status="failed", reason="unknown_clock_action")
    return handler(scheduler, home_id, value, patch_id)


def due_answers(scheduler: ClockScheduler, caller: VerifiedCaller) -> list[Answer]:
    """Collect due schedules for ``caller`` without marking delivered until on_sent fires."""
    if caller.role != "patch" or not (set(caller.parts) & {"speaker", "screen"}):
        return []
    target = DeliveryTarget(working_parts=caller.parts)
    out: list[Answer] = []
    for item in scheduler.pending_due(caller.home_id, patch_id=caller.patch_id):
        prefix = "Late reminder" if item.late else "Reminder due"
        text = f"{prefix}: {item.label}."
        raw = Answer(
            format="homie.answer/1",
            request_id=item.schedule_id,
            status="done",
            spoken=text,
            shown=text,
            signal="ok",
        )
        out.append(deliver(raw, target).patch_answer)
    return out


def wire_clock(
    records: RecordsService, clock: ClockPort, runner: Runner, web_door: WebDoor
) -> ClockScheduler:
    """Create ClockScheduler and attach clock.* execution + post-send delivery ack."""
    scheduler = ClockScheduler(records, clock)
    runner.clock_actions = partial(run_clock_action, scheduler)
    web_door.on_sent_schedule = scheduler.mark_delivered
    return scheduler
