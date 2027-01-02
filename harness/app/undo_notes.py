"""Undo notes: the receipts one patch's adds to one item noted, newest last (REC-3).

A receipt is noted before its add is saved, so a cut between the two leaves a note for a
change that is not there; undo then passes over it to the newest change that is. Before an
undo, its target is marked taken, so a repeat of the undo, or of the add, after it never
reaches back to an older change.
"""

import json
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from contracts.generated.homie_item_1 import ItemAbilitiesItem
from harness.app.clarify_flow import not_noted
from harness.front_door.door import VerifiedCaller
from harness.gate.gate import GateDecision
from harness.ports.errors import PortError
from harness.records.service import RecordsService
from harness.runner.runner import RunInput, Runner, RunResult, receipt_for

MUTATING_ACTIONS = ("collection.remove", "collection.update", "collection.clear")


def will_mutate(
    records: RecordsService, home_id: str, collection: str, action: str, value: str
) -> bool:
    """Whether a collection mutation has a matching target entry to change."""
    if action == "collection.clear":
        return bool(records.read(home_id, collection))
    return bool(records.find_target(home_id, collection, action, value))


UNDO_NAMESPACE = "undo_target"
NOTES_MAX = 20
Notes = list[tuple[str, bool]]


def _parse(raw: str | None) -> Notes:
    """Read the notes; an earlier version kept one receipt as plain text."""
    if not raw:
        return []
    if not raw.startswith("["):
        return [(raw, False)]
    return [(str(receipt), bool(taken)) for receipt, taken in json.loads(raw)]


def _dump(notes: Notes) -> str:
    """Keep only what undo can still reach: the newest taken note and what came after."""
    taken = [index for index, (_, done) in enumerate(notes) if done]
    start = max(taken[-1] if taken else 0, len(notes) - NOTES_MAX)
    return json.dumps([[receipt, done] for receipt, done in notes[start:]])


class UndoNotes:
    """Keeps the undo notes of each patch and item in the home's own store."""

    def __init__(self, records: RecordsService) -> None:
        self._records = records
        self._lock = threading.Lock()

    def _read(self, home_id: str, key: str) -> Notes:
        return _parse(self._records.get_kv(home_id, UNDO_NAMESPACE, key))

    def _change(self, home_id: str, key: str, change: Callable[[Notes], Notes]) -> None:
        with self._lock:
            notes = change(self._read(home_id, key))
            self._records.put_kv(home_id, UNDO_NAMESPACE, key, _dump(notes))

    def note(self, home_id: str, key: str, receipt: str) -> bool:
        """Note a receipt as the newest; False when an undo already took it, so it stays."""
        with self._lock:
            notes = self._read(home_id, key)
            if (receipt, True) in notes:
                return False
            notes = [note for note in notes if note[0] != receipt] + [(receipt, False)]
            self._records.put_kv(home_id, UNDO_NAMESPACE, key, _dump(notes))
            return True

    def drop(self, home_id: str, key: str, receipt: str) -> None:
        """Forget a note whose add saved nothing."""
        self._change(home_id, key, lambda notes: [n for n in notes if n[0] != receipt])

    def target(self, home_id: str, key: str, present: Iterable[str]) -> str:
        """The newest noted receipt whose entry is there, stopping at one already taken."""
        there = set(present)
        for receipt, taken in reversed(self._read(home_id, key)):
            if receipt in there:
                return receipt
            if taken:
                return ""
        return ""

    def take(self, home_id: str, key: str, receipt: str) -> None:
        """Mark the undo target taken before it is undone."""
        self._change(home_id, key, lambda notes: [(r, t or r == receipt) for r, t in notes])

    def clear(self, home_id: str, key: str) -> None:
        """Stop undo from reaching past a non-undoable collection change."""
        self._change(home_id, key, lambda _notes: [])

    def prepare(self, home_id: str, key: str, action: str, target_receipt_id: str) -> None:
        """Take an undo target or clear prior notes before a non-undoable collection mutation."""
        if action == "collection.undo" and target_receipt_id:
            self.take(home_id, key, target_receipt_id)
        elif action in MUTATING_ACTIONS:
            self.clear(home_id, key)


@dataclass(frozen=True)
class NotedRun:
    """Inputs for running an ability with undo-note bookkeeping."""

    caller: VerifiedCaller
    decision: GateDecision
    ability: ItemAbilitiesItem
    run_input: RunInput
    undo_key: str


def run_noted(
    records: RecordsService, undo_notes: UndoNotes, runner: Runner, job: NotedRun
) -> RunResult:
    """Run the ability; note new adds, take undo targets, clear notes before mutations."""
    home_id = job.caller.home_id
    try:
        undo_notes.prepare(
            home_id, job.undo_key, job.ability.action, job.run_input.target_receipt_id
        )
    except PortError as exc:
        return not_noted(exc)
    if job.ability.action != "collection.add":
        return runner.run(job.decision, job.ability, job.run_input)
    own = receipt_for(home_id, job.caller.patch_id, job.run_input.request_id)
    if any(e.receipt_id == own for e in records.read(home_id, job.ability.collection)):
        return runner.run(job.decision, job.ability, job.run_input)
    try:
        noted = undo_notes.note(home_id, job.undo_key, own)
    except PortError as exc:
        return not_noted(exc)
    result = runner.run(job.decision, job.ability, job.run_input)
    if noted and not result.added and result.status != "uncertain":
        undo_notes.drop(home_id, job.undo_key, own)
    return result
