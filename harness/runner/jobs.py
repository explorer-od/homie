"""Run a job: the engine chooses, and Homie checks, runs and records every step (RUN-1..4)."""

import secrets
import threading

from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from harness.gate.wider import Answer, AskedFrom
from harness.ports.engine import Outcome
from harness.runner import job_asking, job_grants, job_log
from harness.runner.job_budget import Budget, run_burst
from harness.runner.job_cancel import cancel_question, job_to_cancel
from harness.runner.job_grants import ClaimStatus, GrantStore
from harness.runner.job_memory import current_session_scope, record_finished_turn
from harness.runner.job_record import Job, JobStore, Step, Waiting, digest_of
from harness.runner.job_types import (
    Choice,
    Ended,
    JobConfig,
    JobOutcome,
    JobParts,
    JobRequest,
    ReplyOptions,
    choices,
)
from harness.runner.job_undo import undo_job
from harness.runner.runner import RunInput

DAY_S, MAX_VALUE, MAX_ENTRY = 86400, 1500, 200


class Jobs:
    """Saved jobs for many homes. The engine can act only through ``_perform``."""

    def __init__(self, parts: JobParts, config: JobConfig | None = None) -> None:
        self._parts = parts
        self._store, self._grants = JobStore(parts.records), GrantStore(parts.records)
        self._registry, self._gate = parts.registry, parts.gate
        self._runner, self._engine = parts.runner, parts.engine
        self._clock, self._log = parts.clock, parts.log
        self._config = config or JobConfig()
        self._locks: dict[str, threading.RLock] = {}
        self._job_locks: dict[tuple[str, str], threading.RLock] = {}
        self._budget = Budget(self._store, self._config)
        self._running: set[tuple[str, str]] = set()

    def _lock(self, home_id: str) -> threading.RLock:
        return self._locks.setdefault(home_id, threading.RLock())

    def _job_lock(self, home_id: str, job_id: str) -> threading.RLock:
        return self._job_locks.setdefault((home_id, job_id), threading.RLock())

    def _now(self) -> float:
        return self._clock.now(deadline_s=1.0)

    def start(self, request: JobRequest) -> JobOutcome:
        """Start a job for the home, or return where the same request already stands."""
        home_id = request.home_id
        # A digest, so that a long id stays distinct and no caller text reaches the log.
        said = f"{request.patch_id}\0{request.request_id}"
        job_id = f"job-{digest_of(said)[:32]}"
        with self._lock(home_id):
            job = self._store.load(home_id, job_id)
            if job is not None and (home_id, job_id) in self._running:
                return job_asking.job_outcome(job, "busy")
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
                    said=digest_of(request.text),
                    profile="direct" if request.direct else self._config.version,
                )
                self._store.save(job)
            elif job.said and job.said != digest_of(request.text):
                return job_asking.job_outcome(job, "reused")
            elif job.status != "active":
                if job.waiting is not None and job.waiting.expires_at <= self._now():
                    return self._expire(job, job.waiting)
                return job_asking.job_outcome(job, "waiting" if job.waiting else job.ended)
            self._running.add((home_id, job_id))
        return self._finish_burst(job, request.direct)

    def _finish_burst(self, job: Job, direct: tuple[str, str] | None = None) -> JobOutcome:
        accepted = current_session_scope(self._parts, job)
        try:
            if direct is None:
                return self._work(job, accepted)
            out = self._perform(job, direct[0], direct[1])
            if job.waiting is not None:
                job.status = "waiting"
                self._store.save(job)
                return job_asking.job_outcome(job, "waiting")
            status: Ended = "finished" if out.status == "done" else "failed"
            return self._end(job, status, "", accepted)
        finally:
            self._running.discard((job.home_id, job.job_id))

    def _work(self, job: Job, accepted: str = "") -> JobOutcome:
        """One burst of the engine, then save what it cost and where the job stands."""
        hold = self._budget.reserve(job, int(self._now() // DAY_S))
        if hold is None:
            self._log(job_log.no_budget(job))
            return self._end(job, "limit", "")
        result = run_burst(
            self._parts,
            self._budget,
            job,
            hold,
            perform=lambda ability_id, value: self._perform(job, ability_id, value),
        )
        if result is None:
            return self._end(job, "failed", "")
        if job.waiting is not None:
            job.status = "waiting"
            self._note_changes(job)
            self._store.save(job)
            return job_asking.job_outcome(job, "waiting")
        ended: Ended = "limit" if result.status == "limit" else "finished"
        return self._end(job, ended, result.text, accepted)

    def _end(self, job: Job, status: Ended, text: str, accepted: str = "") -> JobOutcome:
        """Close the job, keeping only receipts and what happened, not the words."""
        if status == "finished":
            record_finished_turn(self._parts, job, accepted_scope=accepted)
        outcome = job_asking.job_outcome(job, status, text)
        self._note_changes(job)
        job_asking.clear_finished(job, status)
        self._store.save(job)
        return outcome

    def _note_changes(self, job: Job) -> None:
        if any(step.changes and step.status in ("done", "uncertain") for step in job.steps):
            self._store.set_last(job.home_id, job.patch_id, job.job_id)

    def _perform(self, job: Job, ability_id: str, value: str) -> Outcome:
        """Carry out one thing the engine asked for, if the gate allows it."""
        with self._lock(job.home_id):
            if job.waiting is not None:
                return Outcome("waiting")
            earlier = next(
                (s for s in job.steps if s.ability_id == ability_id and s.value == value), None
            )
            if earlier is not None and earlier.status != "running":
                return Outcome(job_asking.told(earlier.status), earlier.detail)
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
            return self._decide(job, choice, value, approved=("", ""), earlier=earlier)

    def _asked_from(self, job: Job, target_digest: str) -> AskedFrom:
        owners = self._parts.patch_owners(job.home_id, job.patch_id)
        return job_grants.asked_from_for(job, target_digest, owners, self._grants)

    def _decide(
        self,
        job: Job,
        choice: Choice,
        value: str,
        *,
        approved: tuple[str, str],
        earlier: Step | None,
    ) -> Outcome:
        approval_id, target_ref = approved
        asked_from = self._asked_from(job, self._target(choice))
        shared = True if asked_from.owners is None else not asked_from.owners.personal
        scope = job_asking.GateScope(approval_id, shared, target_ref)
        request = job_asking.gate_request(job, choice, value, self._now(), scope)
        decision = self._gate.decide(request, asked_from)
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
        bad_reason, bad_detail = job_asking.unfit_value_reason(choice.ability, value, MAX_ENTRY)
        if bad_reason:
            step.status, step.detail = "refused", bad_detail
            self._log(job_log.not_run(job, choice, bad_reason))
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
                target_receipt_id=target_ref,
                patch_id=job.patch_id,
            )
            result = self._runner.run(decision, choice.ability, asked)
            self._log(job_log.ran(job, choice.ability.id, asked, result))
            job_asking.record_step(job, step, result, outside=outside)
            if not any(s.changes and s.status in ("done", "uncertain") for s in job.steps):
                self._store.set_last(job.home_id, job.patch_id, previous)
        self._store.save(job)
        return Outcome(job_asking.told(step.status), step.detail)

    def _target(self, choice: Choice | None) -> str:
        ok = choice is not None and choice.ability.action == "tool.call"
        return self._runner.target_digest(choice.ability.connection) if ok and choice else ""

    def _ask(self, job: Job, choice: Choice, value: str) -> None:
        approval_id = f"ask-{secrets.token_hex(8)}"
        ref = ""
        if choice.ability.action in ("collection.remove", "collection.update"):
            found = self._parts.records.find_target(
                job.home_id, choice.ability.collection, choice.ability.action, value
            )
            ref = found or "missing@0"
        digests = (self._registry.digest(job.home_id, choice.item.id), self._target(choice), ref)
        ttl = self._now() + self._config.approval_ttl_s
        job.waiting = job_asking.waiting_for(
            choice, value, approval_id=approval_id, digests=digests, expires_at=ttl
        )
        job.status = "waiting"
        self._store.ask(job, approval_id)
        self._store.save(job)

    def pending(self, home_id: str, *, person: str = "", membership: str = "") -> list[Approval]:
        """What this home's approvers are asked, written by the harness, never by the model."""
        with self._lock(home_id):
            found, expired = job_grants.collect_pending(
                self._parts, self._store, self._grants, home_id, caller=(person, membership)
            )
            for job, waiting in expired:
                self._expire(job, waiting)
            return found

    def claim(self, home_id: str, job_id: str, *, person: str, membership: str = "") -> ClaimStatus:
        """Atomically claim a shared-patch job so one caller wins (R8)."""
        with self._lock(home_id):
            job = self._store.load(home_id, job_id)
            owners = None if job is None else self._parts.patch_owners(home_id, job.patch_id)
            return job_grants.claim_atomic(
                self._store, home_id, job_id, claimant=(person, membership), owners=owners
            )

    def deliverable_to(
        self, home_id: str, job_id: str, patch_id: str, *, person: str = "", membership: str = ""
    ) -> bool:
        """Recheck live routing right before delivering a queued answer (R8)."""
        with self._lock(home_id):
            return job_grants.deliverable_route(
                self._parts, self._store, (home_id, job_id, patch_id), caller=(person, membership)
            )

    def grants(self, home_id: str, *, include_stopped: bool = False) -> list[Grant]:
        """Return this home's stored wider yeses (R7)."""
        with self._lock(home_id):
            return self._grants.list(home_id, include_stopped=include_stopped)

    def cancel_waiting(self, home_id: str, patch_id: str, request_id: str) -> JobOutcome | None:
        """Close the newest question this patch waits on, so no yes can follow (015 R5)."""
        job_id = job_to_cancel(self._store, home_id, patch_id, request_id)
        with self._job_lock(home_id, job_id), self._lock(home_id):
            job = self._store.load(home_id, job_id)
            return cancel_question(self._store, job, request_id, self._now(), self._expire)

    def stop_grant(self, home_id: str, grant_id: str, *, person: str = "") -> bool:
        """Stop one wider yes so it holds from the next call, across restarts (R7)."""
        with self._lock(home_id):
            return job_grants.stop_grant_checked(
                self._parts, self._grants, home_id, grant_id, person=person
            )

    def stop_grants_for_patch(self, home_id: str, patch_id: str) -> int:
        """End every wider yes belonging to a removed patch at once (019 R3)."""
        with self._lock(home_id):
            return self._grants.stop_for_patch(home_id, patch_id)

    def patch_id_of_job(self, home_id: str, job_id: str) -> str:
        """Return the originating patch id for ``job_id``, or ''."""
        with self._lock(home_id):
            job = self._store.load(home_id, job_id)
            return "" if job is None else job.patch_id

    def answer(
        self,
        home_id: str,
        approval_id: str,
        *,
        yes: bool,
        reply: ReplyOptions | None = None,
    ) -> JobOutcome | None:
        """Use a person's answer once. None if there is nothing waiting or caller not allowed."""
        opts = reply or ReplyOptions()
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
                owners = self._parts.patch_owners(home_id, job.patch_id)
                caller = (opts.person, opts.membership)
                if not job_grants.allow_answer(job, caller=caller, claim=opts.claim, owners=owners):
                    return None
                job.waiting = None
                job.status = "active"
                self._store.save(job)
                self._store.drop(home_id, approval_id)
                self._running.add((home_id, job_id))
                widened = Answer(opts.person, opts.lasts, opts.until)
                self._carry_out(job, waiting, yes=yes, widened=widened)
                if job.profile == "direct":
                    self._running.discard((home_id, job_id))
                    ok = any(s.status == "done" for s in job.steps)
                    return self._end(job, "finished" if ok else "failed", "")
            return self._finish_burst(job)

    def _expire(self, job: Job, waiting: Waiting, why: str = "expired") -> JobOutcome:
        """Close a job nobody said yes to in time, or that was taken back: that means no."""
        job.steps.append(job_asking.not_allowed(waiting, why))
        job.waiting = None
        self._log(job_log.not_run(job, waiting, why))
        self._store.drop(job.home_id, waiting.approval_id)
        return self._end(job, "finished", "")

    def _carry_out(self, job: Job, waiting: Waiting, *, yes: bool, widened: Answer) -> None:
        """Run exactly what was shown, or record that it was not allowed."""
        present = self._parts.patch_present(job.home_id, job.patch_id)
        choice = choices(self._registry, job).get(waiting.ability_id) if present else None
        checks = job_asking.CarryChecks(
            yes=yes,
            present=present,
            choice=choice,
            item_ok=self._registry.digest(job.home_id, waiting.item_id) == waiting.item_digest,
            target_ok=self._target(choice) == waiting.target_digest,
        )
        reason = job_asking.refusal_reason(waiting, checks, self._now())
        if reason or choice is None:
            job.steps.append(job_asking.not_allowed(waiting, reason))
            self._log(job_log.not_run(job, waiting, reason))
            self._store.save(job)
            return
        job_grants.maybe_save_grant(self._parts, self._grants, job, (choice, waiting), widened)
        approval = self._gate.issue_approval(job_asking.approval_grant_for(job, waiting, choice))
        self._decide(
            job, choice, waiting.value, approved=(approval, waiting.target_ref), earlier=None
        )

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

    def cost_of(self, home_id: str, patch_id: str, request_id: str) -> tuple[float, float]:
        """Return (recorded_cost_inr, max_job_cost_inr) for one request."""
        job = self._store.load(home_id, f"job-{digest_of(f'{patch_id}\0{request_id}')[:32]}")
        return (job.cost if job is not None else 0.0), self._config.job_cost
