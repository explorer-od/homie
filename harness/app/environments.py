"""Authenticated environments, personal sessions and settings editing (015 T05, R1/R2/R5)."""

import threading
from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal, TypeVar, cast

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_preferences_1 import Preferences
from harness.app.answers import plain
from harness.app.bound_tools import BoundTools
from harness.app.desk import is_phone
from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.front_door.owners import ADMIN
from harness.gate.environment import Access, Binding, Selection, select_binding
from harness.ports.clock import ClockPort
from harness.ports.tools import ToolPort
from harness.records.preferences import InvalidPreferencesError, SettingsRecord
from harness.records.service import RecordsService
from harness.runner.job_types import JobOutcome

_T = TypeVar("_T")

EditStatus = Literal["saved", "conflict", "forbidden", "invalid"]
SettingsScope = Literal["family", "personal"]
DEFAULT_SESSION_S = 300.0
MAX_SESSION_S = 3600.0
EDIT_ERRORS: dict[EditStatus, str] = {
    "forbidden": "You cannot change these settings.",
    "conflict": "Settings changed elsewhere. Please reload and try again.",
    "invalid": "Those settings are not valid.",
}
SESSION_ENDED = "Personal session ended. Please start again."
CLAIMANT_ONLY = "Only the claiming phone may continue this personal job."


@dataclass(frozen=True)
class PersonalSession:
    """One phone-verified personal session bound to a home, patch, job and generation."""

    home_id: str
    patch_id: str
    phone_id: str
    membership: str
    person: str
    expires_at: float
    single_job: bool = True
    job_id: str = ""
    generation: int = 0


@dataclass(frozen=True)
class ResolveOptions:
    """Verified caller permissions and optional explicit target for binding resolution."""

    permitted: frozenset[Binding]
    explicit: Binding | None = None
    personal_job: bool = False
    job_id: str = ""


def _slot_binding(home_id: str, membership: str, prefs: Preferences, slot: str) -> Binding | None:
    for item in prefs.bindings:
        if item.slot == slot:
            return Binding(home=home_id, membership=membership, reference=item.reference)
    return None


class EnvironmentService:
    """Wires verified callers, encrypted preferences and gate environment selection."""

    def __init__(self, records: RecordsService, front_door: FrontDoor, clock: ClockPort) -> None:
        self._records = records
        self._front_door = front_door
        self._clock = clock
        self._sessions: dict[tuple[str, str, str], PersonalSession] = {}
        self._ended_jobs: set[tuple[str, str]] = set()
        self._permitted: set[Binding] = set()
        self._last_selection: dict[tuple[str, str], Selection] = {}
        self._last_patch_by_home: dict[str, VerifiedCaller] = {}
        self._active_ctx = threading.local()
        self._next_gen = 0
        self._lock = threading.Lock()

    def _now(self) -> float:
        return self._clock.now(deadline_s=1.0)

    def _membership_of(self, caller: VerifiedCaller) -> str:
        if not is_phone(caller):
            return ""
        return self._front_door.membership_of(caller.home_id, caller.patch_id)

    def _eligible_for_patch(self, home_id: str, patch_id: str, person: str) -> bool:
        owned = self._front_door.ownership(home_id, patch_id)
        if owned.personal:
            return owned.people == (person,)
        return person in owned.people or person == ADMIN

    def _effective_ttl(self, home_id: str, duration_s: float) -> float:
        family_prefs = SettingsRecord(self._records, home_id, None).read()
        cap = (
            float(family_prefs.session_seconds)
            if family_prefs.session_seconds > 0
            else MAX_SESSION_S
        )
        requested = duration_s if duration_s > 0 else DEFAULT_SESSION_S
        return min(requested, cap)

    def _drop_if_same(self, key: tuple[str, str, str], session: PersonalSession) -> None:
        with self._lock:
            current = self._sessions.get(key)
            if current is not None and current.generation == session.generation:
                del self._sessions[key]
                self._ended_jobs.add((session.home_id, session.job_id))

    def start_session(
        self,
        caller: VerifiedCaller,
        patch_id: str,
        *,
        duration_s: float = 0.0,
        job_id: str = "",
    ) -> PersonalSession | None:
        """Start a phone-verified personal session bound to a non-empty ``job_id``."""
        membership = self._membership_of(caller)
        clean_job = job_id.strip()
        if not membership or not clean_job or not self._front_door.has(caller.home_id, patch_id):
            return None
        if not self._eligible_for_patch(caller.home_id, patch_id, caller.person):
            return None
        ttl = self._effective_ttl(caller.home_id, duration_s)
        with self._lock:
            self._next_gen += 1
            session = PersonalSession(
                caller.home_id,
                patch_id,
                caller.patch_id,
                membership,
                caller.person,
                self._now() + ttl,
                duration_s <= 0,
                clean_job,
                self._next_gen,
            )
            self._sessions[(caller.home_id, patch_id, clean_job)] = session
        return session

    def finish_job(self, home_id: str, patch_id: str, job_id: str) -> bool:
        """Invalidate the session bound to ``job_id``; ignore unrelated sessions."""
        key = (home_id, patch_id, job_id)
        with self._lock:
            if key in self._sessions:
                del self._sessions[key]
                return True
        return False

    def active_session(
        self, home_id: str, patch_id: str, *, job_id: str = ""
    ) -> PersonalSession | None:
        """Return the live, non-expired, job-matching session for ``patch_id``, or None."""
        key = (home_id, patch_id, job_id)
        with self._lock:
            session = self._sessions.get(key)
        if session is None:
            return None
        live = (
            self._now() < session.expires_at
            and self._front_door.has(home_id, session.phone_id)
            and self._eligible_for_patch(home_id, patch_id, session.person)
        )
        if not live:
            self._drop_if_same(key, session)
            return None
        return session

    def read_settings(self, caller: VerifiedCaller, scope: SettingsScope) -> Preferences | None:
        """Read family or the caller's member-scoped personal preferences; None if not live."""
        membership = self._membership_of(caller)
        if not membership:
            return None
        target = None if scope == "family" else membership
        return SettingsRecord(self._records, caller.home_id, target).read()

    def edit_settings(
        self, caller: VerifiedCaller, scope: SettingsScope, edit: Preferences
    ) -> EditStatus:
        """Apply a revision-checked edit; family is admin-only, personal is member-scoped."""
        membership = self._membership_of(caller)
        if not membership:
            return "forbidden"
        if scope == "family" and caller.role != "admin":
            return "forbidden"
        target = None if scope == "family" else membership
        record = SettingsRecord(self._records, caller.home_id, target)
        try:
            saved = record.save(edit)
        except InvalidPreferencesError:
            return "invalid"
        return "saved" if saved else "conflict"

    def forget_home(self, home_id: str) -> None:
        """Drop all in-memory personal sessions and cached selections for an erased home."""
        with self._lock:
            for key in [k for k in self._sessions if k[0] == home_id]:
                del self._sessions[key]
            self._ended_jobs = {item for item in self._ended_jobs if item[0] != home_id}
            self._permitted = {b for b in self._permitted if b.home != home_id}
            self._last_selection = {
                k: v for k, v in self._last_selection.items() if k[0] != home_id
            }
            self._last_patch_by_home.pop(home_id, None)

    def allow_binding(self, binding: Binding) -> None:
        """Grant permission for ``binding`` so live environment selection may choose it."""
        with self._lock:
            self._permitted.add(binding)

    def revoke_binding(self, binding: Binding) -> None:
        """Revoke permission for ``binding`` so live environment selection refuses it."""
        with self._lock:
            self._permitted.discard(binding)

    def last_selection(self, home_id: str, patch_id: str) -> Selection | None:
        """Return the most recent live binding selection for ``(home_id, patch_id)``."""
        with self._lock:
            return self._last_selection.get((home_id, patch_id))

    def _session_by_job(self, home_id: str, job_id: str) -> PersonalSession | None:
        with self._lock:
            for session in self._sessions.values():
                if session.home_id == home_id and session.job_id == job_id:
                    return session
        return None

    def handle_approval(
        self,
        caller: VerifiedCaller,
        approval: Approval,
        decide_raw: Callable[[VerifiedCaller, Approval], tuple[Answer, JobOutcome | None]],
    ) -> Answer:
        """Enforce live claimed sessions on approval and bind/finish sessions on outcome."""
        with self._lock:
            ended = (caller.home_id, approval.job_id) in self._ended_jobs
        if ended:
            return plain(approval.approval_id, "en", "refused", SESSION_ENDED)
        existing = self._session_by_job(caller.home_id, approval.job_id)
        if existing is not None:
            live = self.active_session(caller.home_id, existing.patch_id, job_id=approval.job_id)
            if live is None:
                return plain(approval.approval_id, "en", "refused", SESSION_ENDED)
            if live.phone_id != caller.patch_id:
                return plain(approval.approval_id, "en", "refused", CLAIMANT_ONLY)
        with self._lock:
            patch_caller = (
                VerifiedCaller(caller.home_id, existing.patch_id, "patch", (), approver=False)
                if existing is not None
                else self._last_patch_by_home.get(caller.home_id)
            )
        if approval.decision == "yes" and patch_caller is not None:
            denied = self.check_patch_request(patch_caller, approval.job_id, "en")
            if denied is not None:
                return denied
        answer, outcome = self.run_with_context(
            patch_caller, approval.job_id, lambda: decide_raw(caller, approval)
        )
        if outcome is not None:
            if approval.claim and approval.decision == "yes":
                self.start_session(caller, outcome.patch_id, job_id=outcome.job_id)
            if outcome.status != "waiting":
                self.finish_job(caller.home_id, outcome.patch_id, outcome.job_id)
        return answer

    def handle_wire_edit(self, caller: object, payload: dict[str, object]) -> Answer:
        """Apply a ``homie.preferences/1`` edit received over the phone WebSocket."""
        known = cast("VerifiedCaller", caller)
        scope: SettingsScope = "family" if payload.get("scope") == "family" else "personal"
        clean = {k: v for k, v in payload.items() if k != "scope"}
        edit = Preferences.model_validate(clean)
        outcome = self.edit_settings(known, scope, edit)
        req_id = f"pref-{edit.revision}"
        if outcome == "saved":
            return plain(req_id, edit.language or "en", "done", "Saved.")
        return plain(req_id, edit.language or "en", "refused", EDIT_ERRORS[outcome])

    def resolve_for_patch(
        self,
        caller: VerifiedCaller,
        slot: str,
        *,
        job_id: str = "",
        permitted: frozenset[Binding] | None = None,
    ) -> Selection:
        """Resolve and record the live environment binding for a patch request."""
        with self._lock:
            home_permitted = (
                permitted
                if permitted is not None
                else frozenset(b for b in self._permitted if b.home == caller.home_id)
            )
        has_personal = (
            self.active_session(caller.home_id, caller.patch_id, job_id=job_id) is not None
        )
        opts = ResolveOptions(permitted=home_permitted, personal_job=has_personal, job_id=job_id)
        sel = self.resolve_binding(caller.home_id, caller.patch_id, slot, opts)
        with self._lock:
            self._last_selection[(caller.home_id, caller.patch_id)] = sel
        return sel

    def _configured_slots(self, home_id: str, job_id: str, patch_id: str) -> tuple[str, ...]:
        slots = {b.slot for b in SettingsRecord(self._records, home_id, None).read().bindings}
        session = self.active_session(home_id, patch_id, job_id=job_id)
        if session is not None:
            pers = SettingsRecord(self._records, home_id, session.membership).read()
            slots |= {b.slot for b in pers.bindings}
        return tuple(sorted(slots))

    def run_with_context(
        self, caller: VerifiedCaller | None, job_id: str, fn: Callable[[], _T]
    ) -> _T:
        """Bind ``(caller, job_id)`` for live tool target resolution during ``fn``."""
        prev = getattr(self._active_ctx, "value", None)
        self._active_ctx.value = (caller, job_id) if caller is not None else None
        try:
            return fn()
        finally:
            self._active_ctx.value = prev

    def resolve_connection(self, connection: str) -> str:
        """Resolve a tool connection slot to its permitted binding target when configured."""
        ctx = cast("tuple[VerifiedCaller, str] | None", getattr(self._active_ctx, "value", None))
        if ctx is None:
            return connection
        caller, job_id = ctx
        if connection not in self._configured_slots(caller.home_id, job_id, caller.patch_id):
            return connection
        sel = self.resolve_for_patch(caller, connection, job_id=job_id)
        return sel.binding.reference if sel.binding is not None else connection

    def bind_request_job(self, home_id: str, patch_id: str, request_id: str, job_id: str) -> None:
        """Move any session pre-bound to ``request_id`` onto the created ``job_id``."""
        with self._lock:
            session = self._sessions.pop((home_id, patch_id, request_id), None)
            if session is not None:
                self._sessions[(home_id, patch_id, job_id)] = replace(session, job_id=job_id)

    def start_job(
        self,
        caller: VerifiedCaller,
        request_id: str,
        start_raw: Callable[[], tuple[Answer, str]],
    ) -> Answer:
        """Run a job start with active target context and rebind any pre-bound session."""
        answer, job_id = self.run_with_context(caller, request_id, start_raw)
        self.bind_request_job(caller.home_id, caller.patch_id, request_id, job_id)
        return answer

    def wrap_tools(self, inner: ToolPort | None) -> ToolPort | None:
        """Wrap ``ToolPort`` so live calls route to the resolved permitted binding target."""
        return BoundTools(inner, self.resolve_connection) if inner is not None else None

    def check_patch_request(
        self, caller: VerifiedCaller, request_id: str, language: str
    ) -> Answer | None:
        """Resolve every configured slot for ``caller``; refuse if any is denied."""
        with self._lock:
            self._last_patch_by_home[caller.home_id] = caller
        for slot in self._configured_slots(caller.home_id, request_id, caller.patch_id):
            if self.resolve_for_patch(caller, slot, job_id=request_id).source == "deny":
                return plain(request_id, language, "refused", "Destination not allowed.")
        return None

    def resolve_binding(
        self, home_id: str, patch_id: str, slot: str, options: ResolveOptions
    ) -> Selection:
        """Resolve effective destination for ``slot`` through the gate without silent fallback."""
        owned = self._front_door.ownership(home_id, patch_id)
        session = self.active_session(home_id, patch_id, job_id=options.job_id)
        membership = session.membership if session is not None else ""
        assigned: frozenset[str] = frozenset({membership}) if membership else frozenset()
        family_prefs = SettingsRecord(self._records, home_id, None).read()
        family_b = _slot_binding(home_id, "", family_prefs, slot)
        personal_b: Binding | None = None
        if membership:
            personal_prefs = SettingsRecord(self._records, home_id, membership).read()
            personal_b = _slot_binding(home_id, membership, personal_prefs, slot)
        access = Access(
            home=home_id,
            permitted=options.permitted,
            membership=membership,
            assigned=assigned,
            personal_patch=owned.personal,
            personal_job=options.personal_job,
        )
        return select_binding(
            access, family=family_b, personal=personal_b, explicit=options.explicit
        )
