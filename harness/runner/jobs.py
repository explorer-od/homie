"""Run a job: the engine chooses, and Homie checks, runs and records every step (RUN-1..4)."""

import hashlib
import secrets
import threading
from dataclasses import replace

from contracts.generated.homie_approval_1 import Approval
from harness.gate.gate import ApprovalGrant, compute_payload_digest
from harness.ports.engine import Allowance, BurstResult, Goal, Offer, Outcome, PastStep
from harness.ports.errors import PortError
from harness.runner import job_log
from harness.runner.job_asking import approval_for, gate_request, not_allowed, told, waiting_for
from harness.runner.job_budget import Budget, Hold
from harness.runner.job_record import Job, JobStore, Step, Waiting
from harness.runner.job_types import (
    Choice,
    Ended,
    JobConfig,
    JobOutcome,
    JobParts,
    JobRequest,
    choices,
)
from harness.runner.job_undo import undo_job
from harness.runner.runner import RunInput, RunResult

DAY_S = 86400
MAX_DETAIL = 1000
MAX_VALUE = 1500
MAX_ENTRY = 200  # one list line of homie.answer/1


class Jobs:
    """Saved jobs for many homes. The engine can act only through ``_perform``."""

    def __init__(self, parts: JobParts, config: JobConfig | None = None) -> None:
        self._parts = parts
        self._store = JobStore(parts.records)
        self._registry = parts.registry
        self._gate = parts.gate
        self._runner = parts.runner
        self._engine = parts.engine
        self._clock = parts.clock
        self._log = parts.log
        self._config = config or JobConfig()
        self._locks: dict[str, threading.RLock] = {}
        self._job_locks: dict[tuple[str, str], threading.RLock] = {}
        self._budget = Budget(self._store, self._config)
        self._running: set[tuple[str, str]] = set()

    def _lock(self, home_id: str) -> threading.RLock:
        """One lock for each home, so jobs that change the same home take turns."""
        return self._locks.setdefault(home_id, threading.RLock())

    def _job_lock(self, home_id: str, job_id: str) -> threading.RLock:
        """Held while one job is worked on; always taken before the home's lock."""
        return self._job_locks.setdefault((home_id, job_id), threading.RLock())

    def _now(self) -> float:
        return self._clock.now(deadline_s=1.0)

    def start(self, request: JobRequest) -> JobOutcome:
        """Start a job for the home, or return where the same request already stands."""
        home_id = request.home_id
        # A digest, so that a long id stays distinct and no caller text reaches the log.
        said = f"{request.patch_id}\0{request.request_id}"
        job_id = f"job-{hashlib.sha256(said.encode()).hexdigest()[:32]}"
        with self._lock(home_id):
            # A repeat of a request still being worked on is told so, and does not wait.
            job = self._store.load(home_id, job_id)
            if job is not None and (home_id, job_id) in self._running:
                return self._outcome(job, "busy")
        with self._job_lock(home_id, job_id):
            return self._start(request, job_id)

    def _start(self, request: JobRequest, job_id: str) -> JobOutcome:
        home_id = request.home_id
        with self._lock(home_id):
            job = self._store.load(home_id, job_id)
            if job is None:
                job = Job(
                    job_id=job_id,
                    home_id=home_id,
                    patch_id=request.patch_id,
                    patch_parts=request.patch_parts,
                    request_id=request.request_id,
                    language=request.language,
                    text=request.text,
                    created_at=self._now(),
                    said=_digest(request.text),
                    profile=self._config.version,
                )
                self._store.save(job)
            elif job.said and job.said != _digest(request.text):
                return self._outcome(job, "reused")
            elif job.status != "active":
                if job.waiting is not None and job.waiting.expires_at <= self._now():
                    return self._expire(job, job.waiting)
                return self._outcome(job, "waiting" if job.waiting else job.ended)
            self._running.add((home_id, job_id))
        return self._finish_burst(job)

    def _finish_burst(self, job: Job) -> JobOutcome:
        try:
            return self._work(job)
        finally:
            self._running.discard((job.home_id, job.job_id))

    def _work(self, job: Job) -> JobOutcome:
        """One burst of the engine, then save what it cost and where the job stands."""
        hold = self._budget.reserve(job, int(self._now() // DAY_S))
        if hold is None:
            self._log(job_log.no_budget(job))
            return self._end(job, "limit", "")
        result = self._burst(job, hold)
        if result is None:
            return self._end(job, "failed", "")
        if job.waiting is not None:
            job.status = "waiting"
            self._note_changes(job)
            self._store.save(job)
            return self._outcome(job, "waiting")
        return self._end(job, "limit" if result.status == "limit" else "finished", result.text)

    def _burst(self, job: Job, hold: Hold) -> BurstResult | None:
        """Run one burst and record what it used, however it ends; None if the engine broke."""
        offers = tuple(
            Offer(ability_id, choice.ability.description or ability_id)
            for ability_id, choice in sorted(choices(self._registry, job).items())
            if choice.ability.action != "collection.undo"
        )
        past = tuple(
            PastStep(s.ability_id, s.value, Outcome(told(s.status), s.detail)) for s in job.steps
        )
        allowance = Allowance(
            hold.cost, self._config.price_in_per_million, self._config.price_out_per_million
        )
        goal = Goal(job.text, job.language, offers, past, allowance)

        def perform(ability_id: str, value: str) -> Outcome:
            return self._perform(job, ability_id, value)

        started = self._now()
        used, error = BurstResult("limit"), ""
        try:
            used = self._engine.burst(
                goal, perform, max_rounds=self._config.max_rounds, deadline_s=hold.seconds
            )
        except Exception as exc:
            error = type(exc).__name__
            if not isinstance(exc, PortError):
                raise
            used = BurstResult(
                "limit", "", 0, exc.input_tokens, exc.output_tokens, exc.usage_unknown
            )
            return None
        finally:
            self._spend(job, hold, used, self._now() - started, error)
        return used

    def _spend(self, job: Job, hold: Hold, result: BurstResult, seconds: float, error: str) -> None:
        measured = (
            result.input_tokens * self._config.price_in_per_million
            + result.output_tokens * self._config.price_out_per_million
        ) / 1_000_000
        cost = max(hold.cost, measured) if result.usage_unknown else measured
        self._budget.settle(job, hold, cost, seconds)
        self._log(job_log.burst_ended(job, result, cost, seconds, error))

    def _end(self, job: Job, status: Ended, text: str) -> JobOutcome:
        """Close the job, keeping only receipts and what happened, not the words."""
        outcome = self._outcome(job, status, text)
        self._note_changes(job)
        job.status, job.ended = "finished", status
        job.text = ""
        job.waiting = None
        job.steps = [replace(step, value="", detail="") for step in job.steps]
        self._store.save(job)
        return outcome

    def _note_changes(self, job: Job) -> None:
        if any(step.changes and step.status in ("done", "uncertain") for step in job.steps):
            self._store.set_last(job.home_id, job.patch_id, job.job_id)

    def _outcome(self, job: Job, status: Ended, text: str = "") -> JobOutcome:
        return JobOutcome(
            status=status,
            job_id=job.job_id,
            text=text,
            steps=tuple(replace(step) for step in job.steps),
            approval_id=job.waiting.approval_id if job.waiting else "",
            request_id=job.request_id,
            language=job.language,
            patch_id=job.patch_id,
        )

    def _perform(self, job: Job, ability_id: str, value: str) -> Outcome:
        """Carry out one thing the engine asked for, if the gate allows it."""
        with self._lock(job.home_id):
            if job.waiting is not None:
                return Outcome("waiting")
            earlier = next(
                (s for s in job.steps if s.ability_id == ability_id and s.value == value), None
            )
            if earlier is not None and earlier.status != "running":
                return Outcome(told(earlier.status), earlier.detail)
            choice = choices(self._registry, job).get(ability_id)
            if earlier is not None and choice is not None and choice.ability.action == "tool.call":
                # It was sent before a restart and no reply was kept: never send it again.
                earlier.status, earlier.detail = "uncertain", "not known whether it happened"
                self._store.save(job)
                self._log(job_log.not_run(job, earlier, "cut_off"))
                return Outcome("uncertain", earlier.detail)
            if choice is None or choice.ability.action == "collection.undo":
                self._log(job_log.not_run(job, choice, "not_available"))
                return Outcome("refused", "not available")
            if len(value) > MAX_VALUE:
                self._log(job_log.not_run(job, choice, "too_long"))
                return Outcome("refused", "too long")
            return self._decide(job, choice, value, approval_id="", earlier=earlier)

    def _decide(
        self,
        job: Job,
        choice: Choice,
        value: str,
        *,
        approval_id: str,
        earlier: Step | None,
    ) -> Outcome:
        request = gate_request(job, choice, value, approval_id, self._now())
        decision = self._gate.decide(request)
        self._log(job_log.decided(job, decision))
        if decision.verdict == "ask":
            self._ask(job, choice, value)
            return Outcome("waiting")
        step = earlier or Step(choice.ability.id, choice.item.id, value, "running")
        if earlier is None:
            job.steps.append(step)
        step.collection = choice.ability.collection
        outside = choice.ability.action == "tool.call"
        step.changes = (
            choice.ability.effect == "changes"
            if outside
            else choice.ability.action != "collection.list"
        )
        unfit = choice.ability.action == "collection.add" and not (
            value.strip() and len(value) <= MAX_ENTRY
        )
        if unfit:
            step.status, step.detail = "refused", "not a list entry"
            self._log(job_log.not_run(job, choice, "not_an_entry"))
        elif decision.verdict == "no":
            step.status, step.detail = "refused", decision.reason
        else:
            previous = self._store.last(job.home_id, job.patch_id)
            self._store.save(job)
            if step.changes:
                # Noted before it runs, so "undo" reaches a change cut off by a crash.
                self._store.set_last(job.home_id, job.patch_id, job.job_id)
            asked = RunInput(
                home_id=job.home_id,
                item_id=choice.item.id,
                request_id=f"{job.job_id}:{job.steps.index(step)}",
                payload_digest=request.payload_digest,
                value=value,
                patch_id=job.patch_id,
            )
            result = self._runner.run(decision, choice.ability, asked)
            self._log(job_log.ran(job, choice.ability.id, asked, result))
            self._record(job, step, result, outside=outside)
            if not any(s.changes and s.status in ("done", "uncertain") for s in job.steps):
                self._store.set_last(job.home_id, job.patch_id, previous)
        self._store.save(job)
        return Outcome(told(step.status), step.detail)

    def _record(self, job: Job, step: Step, result: RunResult, *, outside: bool) -> None:
        step.status = result.status
        step.detail = "; ".join(result.lines)[:MAX_DETAIL] if result.lines else result.reason
        step.receipt_id = result.receipt_id if result.added else ""
        if step.changes and step.status == "done" and not outside:
            step.changes = result.added
        if outside:
            job.after_outside_text = True

    def _target(self, choice: Choice | None) -> str:
        ok = choice is not None and choice.ability.action == "tool.call"
        return self._runner.target_digest(choice.ability.connection) if ok and choice else ""

    def _ask(self, job: Job, choice: Choice, value: str) -> None:
        approval_id = f"ask-{secrets.token_hex(8)}"
        digests = (self._registry.digest(job.home_id, choice.item.id), self._target(choice))
        job.waiting = waiting_for(
            choice,
            value,
            approval_id=approval_id,
            digests=digests,
            expires_at=self._now() + self._config.approval_ttl_s,
        )
        job.status = "waiting"
        self._store.ask(job, approval_id)
        self._store.save(job)

    def pending(self, home_id: str) -> list[Approval]:
        """What this home's approvers are asked, written by the harness, never by the model."""
        found: list[Approval] = []
        with self._lock(home_id):
            for approval_id in self._store.waiting_ids(home_id):
                job_id = self._store.job_of(home_id, approval_id)
                job = None if job_id is None else self._store.load(home_id, job_id)
                waiting = None if job is None else job.waiting
                if job is None or waiting is None or waiting.approval_id != approval_id:
                    continue
                if waiting.expires_at <= self._now():
                    self._expire(job, waiting)
                    continue
                found.append(approval_for(job, waiting))
        return found

    def answer(self, home_id: str, approval_id: str, *, yes: bool) -> JobOutcome | None:
        """Use a person's answer once. None if there is nothing waiting for it."""
        with self._lock(home_id):
            job_id = self._store.job_of(home_id, approval_id)
        if job_id is None:
            return None
        with self._job_lock(home_id, job_id):
            with self._lock(home_id):
                job = self._store.load(home_id, job_id)
                waiting = None if job is None else job.waiting
                if job is None or waiting is None or waiting.approval_id != approval_id:
                    return None
                job.waiting = None
                job.status = "active"
                # The answer counts once the job says so; the list is tidied after.
                self._store.save(job)
                self._store.drop(home_id, approval_id)
                self._running.add((home_id, job_id))
                self._carry_out(job, waiting, yes=yes)
            return self._finish_burst(job)

    def _expire(self, job: Job, waiting: Waiting) -> JobOutcome:
        """Close a job nobody answered in time: no answer means no."""
        job.steps.append(not_allowed(waiting, "expired"))
        job.waiting = None
        self._log(job_log.not_run(job, waiting, "expired"))
        self._store.drop(job.home_id, waiting.approval_id)
        return self._end(job, "finished", "")

    def _carry_out(self, job: Job, waiting: Waiting, *, yes: bool) -> None:
        """Run exactly what was shown, or record that it was not allowed."""
        present = self._parts.patch_present(job.home_id, job.patch_id)
        choice = choices(self._registry, job).get(waiting.ability_id) if present else None
        expired = waiting.expires_at <= self._now()
        item_ok = self._registry.digest(job.home_id, waiting.item_id) == waiting.item_digest
        changed = (not item_ok) or self._target(choice) != waiting.target_digest
        if not yes or expired or choice is None or changed:
            reason = "expired" if expired else "declined"
            reason = "changed_item" if choice is None or changed else reason
            reason = reason if present else "removed_patch"
            job.steps.append(not_allowed(waiting, reason))
            self._log(job_log.not_run(job, waiting, reason))
            self._store.save(job)
            return
        grant = ApprovalGrant(
            home_id=job.home_id,
            item_id=waiting.item_id,
            ability_id=waiting.ability_id,
            receiver=choice.ability.receiver or "home",
            payload_digest=compute_payload_digest(
                waiting.item_id, waiting.ability_id, waiting.value
            ),
            expires_at=waiting.expires_at,
        )
        approval = self._gate.issue_approval(grant)
        self._decide(job, choice, waiting.value, approval_id=approval, earlier=None)

    def last_change(self, home_id: str, patch_id: str) -> str:
        """The last job from this patch that changed something, or ""."""
        return self._store.last(home_id, patch_id)

    def forget_last(self, home_id: str, patch_id: str) -> None:
        """A later change was made another way, so undo no longer means a job."""
        self._store.set_last(home_id, patch_id, "")

    def undo(self, home_id: str, job_id: str, *, request_id: str = "") -> tuple[int, list[str]]:
        """Take back every change of a job that can be; name the abilities that can't."""
        with self._lock(home_id):
            job = self._store.load(home_id, job_id)
            if job is None:
                return 0, []
            result = undo_job(job, self._parts, self._now(), request_id)
            self._store.save(job)
        return result


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
