"""Homie runtime wiring: front door, planner, gate, runner, and delivery (APP-1, APP-2, HAR-3)."""

import json
import sys
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import cast

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_item_1 import ItemAbilitiesItem
from contracts.generated.homie_request_1 import Request
from harness.adapters.clock.system_clock import SystemClock
from harness.adapters.file_log.file_log import FileLog
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.adapters.web import http_server
from harness.app import clarify_flow
from harness.app import desk as desk_mod
from harness.app.activity_api import ActivityService
from harness.app.answers import fits, phrase_answer, plain, too_long, unsure_answer
from harness.app.arguments import make_parser
from harness.app.clarify_flow import HandlerCrashError, error_answer, not_noted, run_handler
from harness.app.clock_actions import due_answers, wire_clock
from harness.app.environments import EnvironmentService
from harness.app.items_api import ItemsService
from harness.app.key_mark import KEY_MARK, KEY_MARK_NAMESPACE, WRONG_KEY, check_key_mark
from harness.app.keys import ConfigError
from harness.app.lists_api import ListsService
from harness.app.members_api import MembersService
from harness.app.owner import owner_change, set_up, switch_on
from harness.app.read_log import show_log
from harness.app.request_log import RequestLog, Trail
from harness.app.settings import Settings, load_settings
from harness.app.undo_notes import MUTATING_ACTIONS, UndoNotes, will_mutate
from harness.app.web_door import WebDoor
from harness.app.wiring import EngineLinks, build_links
from harness.delivery.clarify import ClarificationBook
from harness.delivery.delivery import DeliveryTarget, deliver
from harness.front_door.door import SYSTEM_HOME, FrontDoor, VerifiedCaller
from harness.gate.gate import Gate, GateDecision, compute_payload_digest
from harness.planner.planner import Planner, PlanOutcome
from harness.ports.clock import ClockPort
from harness.ports.errors import PortError, StorageError
from harness.ports.log import LogPort
from harness.ports.storage import StorePort
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_types import JobParts
from harness.runner.jobs import Jobs
from harness.runner.runner import RunInput, Runner, RunResult, receipt_for

__all__ = ["KEY_MARK", "KEY_MARK_NAMESPACE", "HomieRuntime", "run_cli"]

TRIAL_NAMESPACE, TRIAL_MARK, MAX_CODES = "trial", "home", 20
LOG_FOLDER, LAST_LINES_S, OUTPUT_PARTS = "logs", 2.0, {"screen", "speaker", "light", "buzzer"}
RequestHandler = Callable[[VerifiedCaller, Request], Answer]
ServeFn = Callable[..., None]


class HomieRuntime:
    """Wires settings, records, front door, registry, planner, gate, runner, and delivery."""

    def __init__(
        self,
        settings: Settings,
        *,
        store: StorePort | None = None,
        clock: ClockPort | None = None,
        handler: RequestHandler | None = None,
        links: EngineLinks | None = None,
    ) -> None:
        self.settings = settings
        self._homes = (SYSTEM_HOME, settings.bootstrap_home, *settings.named_homes)
        try:
            self._store: StorePort = store or SqlCipherStore(settings.data_dir, settings.master_key)
        except StorageError:
            raise ConfigError(WRONG_KEY) from None
        self._clock: ClockPort = clock or SystemClock()
        links = links or EngineLinks()
        self.log: LogPort = links.log or FileLog(settings.data_dir / LOG_FOLDER)
        self._told = RequestLog(self.log, self._clock)
        self._custom_handler = handler
        self.in_flight, self.stopped = 0, False
        self.records = RecordsService(self._store, self._clock)
        self.front_door = FrontDoor(self.records, self._clock)
        self.check_master_key()
        self.registry = Registry(self.records)
        self.gate = Gate(self.registry, reviewed_tools=links.reviewed_tools)
        self.planner = Planner(self.registry)
        self.undo_notes = UndoNotes(self.records)
        self._engine_on = settings.engine.kind != "off"
        if self._engine_on and links.engine is None:
            raise ConfigError("HOMIE_ENGINE is on but this server has no engine to use")
        self.environments = EnvironmentService(self.records, self.front_door, self._clock)
        tools = self.environments.wrap_tools(links.tools)
        self.runner = Runner(self.records, self.registry, self._clock, tools=tools)
        engine = (links.engine if self._engine_on else None) or desk_mod.NoEngine()
        parts = JobParts(
            self.records,
            self.registry,
            self.gate,
            self.runner,
            engine,
            self._clock,
            self._told.job,
            self.front_door.has,
            partial(desk_mod.patch_owners_of, self.front_door),
        )
        self.desk = desk_mod.Desk(Jobs(parts, settings.engine.config), self.front_door.ownership)
        self.clarifications = ClarificationBook(self.records)
        self.front_door.on_erase.extend(
            (self.desk.forget_home, self.environments.forget_home, self.clarifications.forget_home)
        )
        self.web_door = WebDoor(self.front_door, self.desk, self._told)
        self.scheduler = wire_clock(self.records, self._clock, self.runner, self.web_door)
        self.items_api = ItemsService(self.registry, self._told)
        self.activity = ActivityService(self.records, self._clock, self._told)
        self.lists_api = ListsService(self.records, self.registry)
        self.members_api = MembersService(self.front_door)

    def make_trial(self) -> None:
        """Mark this data folder as a trial home."""
        self.records.put_kv(SYSTEM_HOME, TRIAL_NAMESPACE, TRIAL_MARK, "1")

    def is_trial(self) -> bool:
        """Whether the trial command made this data folder."""
        return self.records.get_kv(SYSTEM_HOME, TRIAL_NAMESPACE, TRIAL_MARK) == "1"

    def waiting_approvals(self, caller: VerifiedCaller) -> list[Approval]:
        """What an approving phone is asked."""
        return self.desk.waiting(caller)

    def held_answers(self, caller: VerifiedCaller, *, consume: bool = True) -> list[Answer]:
        """Answers that became ready after the patch stopped listening, fitted to it now."""
        if not (set(caller.parts) & OUTPUT_PARTS):
            return []
        target = DeliveryTarget(working_parts=caller.parts)
        return [deliver(a, target).patch_answer for a in self.desk.held(caller, consume=consume)]

    def handle_approval(self, caller: VerifiedCaller, approval: Approval) -> Answer:
        """Use a person's answer, and always answer the phone."""
        trail = self._told.trail(caller, http_server.name_of_approval(approval.approval_id))
        trail.say("request.arrived", patch=caller.patch_id, kind="approval")
        act = partial(self.environments.handle_approval, caller, approval, self.desk.decide_raw)
        return self._answered(trail, approval.approval_id, "en", act)

    def _is_replay(self, caller: VerifiedCaller, collection: str, request_id: str) -> bool:
        """Whether this patch's request already saved its entry, so it is a repeat."""
        own = receipt_for(caller.home_id, caller.patch_id, request_id)
        return any(e.receipt_id == own for e in self.records.read(caller.home_id, collection))

    def _run_noted(
        self,
        caller: VerifiedCaller,
        decision: GateDecision,
        ability: ItemAbilitiesItem,
        run_input: RunInput,
        undo_key: str,
    ) -> RunResult:
        """Run the ability; note new adds, take undo targets, clear notes before mutations."""
        home_id = caller.home_id
        try:
            self.undo_notes.prepare(home_id, undo_key, ability.action, run_input.target_receipt_id)
        except PortError as exc:
            return not_noted(exc)
        if ability.action != "collection.add" or self._is_replay(
            caller, ability.collection, run_input.request_id
        ):
            return self.runner.run(decision, ability, run_input)
        own = receipt_for(home_id, caller.patch_id, run_input.request_id)
        try:
            noted = self.undo_notes.note(home_id, undo_key, own)
        except PortError as exc:
            return not_noted(exc)
        result = self.runner.run(decision, ability, run_input)
        if noted and not result.added and result.status != "uncertain":
            self.undo_notes.drop(home_id, undo_key, own)
        return result

    def _decide(
        self, caller: VerifiedCaller, plan: PlanOutcome, ability: ItemAbilitiesItem, digest: str
    ) -> GateDecision:
        now_s = self._clock.now(deadline_s=1.0)
        req = clarify_flow.build_gate_request(
            caller, plan, digest, now_s, private=ability.about == "person"
        )
        return self.gate.decide(req)

    def _start_job(self, caller: VerifiedCaller, request: Request) -> Answer:
        raw = partial(self.desk.start_raw, caller, request)
        run = partial(self.environments.start_job, caller, request.request_id, raw)
        cost = partial(self.desk.jobs.cost_of, caller.home_id, caller.patch_id, request.request_id)
        return self.activity.run_engine_job(caller, request, run, cost)

    def _run_pipeline(self, caller: VerifiedCaller, request: Request, trail: Trail) -> Answer:
        target = DeliveryTarget(working_parts=caller.parts)
        reason, text = desk_mod.refused_caller_reason(self.front_door, caller)
        if reason:
            trail.say("request.refused", reason=reason)
            raw = plain(request.request_id, request.language, "refused", text)
            return deliver(raw, target).patch_answer if caller.role == "patch" else raw
        now_s = self._clock.now(deadline_s=1.0)
        replied = clarify_flow.reply_if_clarification(
            self.clarifications,
            caller,
            request,
            now_s,
            resume=lambda r: self._run_pipeline(caller, r, trail),
        )
        if replied is not None:
            return replied
        denied = self.environments.check_patch_request(caller, request.request_id, request.language)
        if denied is not None:
            return deliver(denied, target).patch_answer
        plan = self.planner.plan(caller.home_id, caller.parts, request)
        p, reg = self.planner, self.registry
        request, plan = clarify_flow.plan_other_language(p, reg, caller, request, plan)
        trail.understood(plan)
        undoing = plan.ability is not None and plan.ability.action == "collection.undo"
        engine = partial(self._start_job, caller, request) if self._engine_on else None
        answer = self.desk.unknown(caller, request, engine) if plan.kind == "unsupported" else None
        answer = self.desk.undo(caller, request) if undoing else answer
        if answer is not None:
            return deliver(answer, target).patch_answer
        if plan.kind == "ask":
            ask = clarify_flow.ClarifyAsk(caller, request, plan.question, now_s)
            return clarify_flow.ask_for_plan(self.clarifications, self.registry, ask, plan.item_id)
        return self._run_matched(caller, request, plan, trail, target)

    def _run_matched(
        self,
        caller: VerifiedCaller,
        request: Request,
        plan: PlanOutcome,
        trail: Trail,
        target: DeliveryTarget,
    ) -> Answer:
        if plan.kind != "match" or plan.ability is None or plan.phrase is None:
            raw = plain(request.request_id, request.language, "unsupported", plan.question)
            return deliver(raw, target).patch_answer
        ability = plan.ability
        if ability.action == "collection.add" and not fits(plan.phrase, plan.value):
            trail.say("request.refused", reason="too_long")
            return too_long(request, target)
        undo_key, previous = json.dumps([caller.patch_id, plan.item_id]), ""
        if ability.action == "collection.undo":
            rows = (e.receipt_id for e in self.records.read(caller.home_id, ability.collection))
            previous = self.undo_notes.target(caller.home_id, undo_key, rows)
        if ability.action in MUTATING_ACTIONS and not will_mutate(
            self.records, caller.home_id, ability.collection, ability.action, plan.value
        ):
            missing = RunResult(status="failed", reason="missing")
            raw = phrase_answer(request, plan.phrase, plan.value, missing, caller.parts)
            return deliver(raw, target).patch_answer
        digest = compute_payload_digest(plan.item_id, plan.ability_id, plan.value, previous)
        decision = self._decide(caller, plan, ability, digest)
        trail.decided(decision)
        if decision.verdict == "ask":
            raw = self.desk.start_direct(caller, request, ability.id, plan.value)
            return deliver(raw, target).patch_answer
        run_input = RunInput(
            home_id=caller.home_id,
            item_id=plan.item_id,
            request_id=request.request_id,
            payload_digest=digest,
            value=plan.value,
            target_receipt_id=previous,
            patch_id=caller.patch_id,
        )
        result = trail.ran(
            run_input,
            ability.id,
            lambda: self._run_noted(caller, decision, ability, run_input, undo_key),
        )
        if result.saved == "yes":
            self.desk.changed_without_a_job(caller)
        unsure = result.status == "uncertain" and ability.action != "collection.list"
        said = phrase_answer(request, plan.phrase, plan.value, result, caller.parts)
        return deliver(unsure_answer(request) if unsure else said, target).patch_answer

    def handle_request(self, caller: VerifiedCaller, request: Request) -> Answer:
        """Answer every request once, with a failure answer when stopping or anything breaks."""
        trail, h = self._told.arrived(caller, request), self._custom_handler
        act = (
            partial(h, caller, request)
            if h
            else partial(self._run_pipeline, caller, request, trail)
        )
        return self._answered(trail, request.request_id, request.language, act)

    def _answered(
        self, trail: Trail, request_id: str, language: str, work: Callable[[], Answer]
    ) -> Answer:
        if self.stopped:
            trail.say("request.refused", reason="stopping")
            return trail.answered(error_answer(request_id, language, "Server is stopping."))
        self.in_flight += 1
        try:
            return trail.answered(run_handler(work))
        except HandlerCrashError as exc:
            trail.crashed(exc.__cause__ or exc)
            return trail.answered(error_answer(request_id, language, "I couldn't do that."))
        finally:
            self.in_flight -= 1

    def check_master_key(self) -> None:
        """Refuse to start when the main key does not open the data already stored (APP-1)."""
        check_key_mark(self.records, self._store, self._homes)

    def say_started(self) -> None:
        """Log that the server starts serving."""
        self._told.server("server.started")

    def stop(self) -> None:
        """Refuse new requests from now on."""
        self.stopped = True
        self._told.server("server.stopping")

    def _waiting_cb(self, caller: object) -> list[http_server.WaitingItem]:
        c = cast("VerifiedCaller", caller)
        a = [*self.held_answers(c, consume=False), *due_answers(self.scheduler, c)]
        b = [*self.waiting_approvals(c), *self.desk.grants(c), *self.environments.wire_settings(c)]
        return [*a, *b]

    def web_app(
        self, *, page_dir: Path | None = None, allowed_hosts: frozenset[str] = frozenset()
    ) -> web.Application:
        """Build the web application that serves pairing, health, the phone page and socket."""
        if self._engine_on and not self.is_trial():
            raise ConfigError("an online HOMIE_ENGINE serves only a trial home")
        return http_server.build_web_app(
            http_server.WebCallbacks(
                pair=self.web_door.pair,
                verify=self.web_door.verify,
                on_hello=self.web_door.hello,
                on_request=lambda c, r: self.handle_request(cast("VerifiedCaller", c), r),
                on_stop=self.stop,
                on_approval=lambda c, a: self.handle_approval(cast("VerifiedCaller", c), a),
                waiting=self._waiting_cb,
                on_grant=lambda c, g: self.desk.handle_grant(cast("VerifiedCaller", c), g),
                on_preferences=self.environments.handle_wire_edit,
                on_items=lambda c, a, b: self.items_api.handle(cast("VerifiedCaller", c), a, b),
                on_activity=lambda c, d: self.activity.read_activity(cast("VerifiedCaller", c), d),
                on_limits=lambda c, b: self.activity.edit_limits(cast("VerifiedCaller", c), b),
                on_lists=self.lists_api.read_lists,
                on_list_mutate=self.lists_api.mutate,
                on_members=self.members_api.handle,
                on_sent=self.web_door.sent,
                on_lost=self.web_door.lost,
                on_failed=self.web_door.failed,
            ),
            page_dir=page_dir or desk_mod.default_phone_page_dir(),
            allowed_hosts=allowed_hosts or self.settings.allowed_hosts,
        )


def run_cli(argv: Sequence[str], env: Mapping[str, str], *, serve: ServeFn | None = None) -> None:
    """Start the server issuing pairing codes, or make one owner change and exit."""
    parser = make_parser()
    args = parser.parse_args(list(argv))
    if args.setup:
        set_up(env)
        return
    if not 1 <= args.codes <= MAX_CODES:
        raise ConfigError(f"--codes must be between 1 and {MAX_CODES}")
    settings = load_settings(env)
    if args.log:
        now_s = SystemClock().now(deadline_s=1.0)
        sys.stdout.write(show_log(settings.data_dir / LOG_FOLDER, args.log, now_s))
        return
    empty = not any(settings.data_dir.iterdir())
    homes = [str(home).strip() for home in args.issue_codes] or [settings.bootstrap_home]
    named = tuple(filter(None, (*homes, str(args.home or "").strip())))
    runtime = HomieRuntime(replace(settings, named_homes=named), links=build_links(settings.engine))
    runtime.check_master_key()
    if args.install or args.switch_on:
        owner_change(parser, args, runtime.registry, settings.bootstrap_home)
        return
    if args.make_trial:
        if not (empty or runtime.is_trial()):
            raise ConfigError("--make-trial needs an empty data folder")
        runtime.make_trial()
    for home_id in filter(None, homes):
        switch_on(runtime.registry, home_id, settings.switch_on)
        for _ in range(args.codes):
            c = runtime.front_door.issue_code(home_id)
            sys.stdout.write(f"PAIRING_CODE home={home_id} code={c}\n")
    for home_id in filter(None, (str(home).strip() for home in args.approver_codes)):
        c = runtime.front_door.issue_code(home_id, approver=True)
        sys.stdout.write(f"APPROVER_CODE home={home_id} code={c}\n")
    sys.stdout.flush()
    runtime.say_started()
    (serve or web.run_app)(runtime.web_app(), host=settings.host, port=settings.port)
    with suppress(PortError):
        runtime.log.flush(deadline_s=LAST_LINES_S)
