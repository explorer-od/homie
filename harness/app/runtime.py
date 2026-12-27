"""Homie runtime wiring: front door, planner, gate, runner, and delivery (APP-1, APP-2, HAR-3)."""

import argparse
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import cast

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_item_1 import ItemAbilitiesItem
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.adapters.clock.system_clock import SystemClock
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.adapters.web.http_server import (
    HTTP_SERVICE_UNAVAILABLE,
    HTTP_TOO_MANY_REQUESTS,
    HTTP_UNAUTHORIZED,
    HttpAuthError,
    WebCallbacks,
    build_web_app,
)
from harness.app.answers import fits, phrase_answer, plain, too_long
from harness.app.desk import ONLY_APPROVES, Desk, NoEngine
from harness.app.keys import ConfigError
from harness.app.owner import owner_change, set_up, switch_on
from harness.app.settings import Settings, load_settings
from harness.app.undo_notes import UndoNotes
from harness.app.wiring import EngineLinks, build_links, log_line
from harness.delivery.delivery import DeliveryTarget, deliver
from harness.front_door.door import (
    SYSTEM_HOME,
    FrontDoor,
    FrontDoorError,
    FrontDoorUnavailableError,
    RateLimitedError,
    UnauthorizedError,
    VerifiedCaller,
)
from harness.gate.gate import Gate, GateDecision, GateRequest, compute_payload_digest
from harness.planner.planner import Planner
from harness.ports.clock import ClockPort
from harness.ports.errors import PortError, StorageCorruptError, StorageError
from harness.ports.storage import StorePort
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.job_types import JobParts
from harness.runner.jobs import Jobs
from harness.runner.runner import RunInput, Runner, RunResult, receipt_for

KEY_MARK_NAMESPACE = "key_mark"
KEY_MARK = "main_key"
TRIAL_NAMESPACE, TRIAL_MARK = "trial", "home"
KEY_CHECK_S = 2.0
WRONG_KEY = "HOMIE_MASTER_KEY does not open the data already in HOMIE_DATA_DIR"
UNPROVED_KEY = (
    "HOMIE_MASTER_KEY cannot be checked against the data already in HOMIE_DATA_DIR: "
    "name one of its homes with HOMIE_BOOTSTRAP_HOME or --issue-code"
)

RequestHandler = Callable[[VerifiedCaller, Request], Answer]


ServeFn = Callable[..., None]
MAX_CODES = 20
OUTPUT_PARTS = {"screen", "speaker", "light", "buzzer"}


class HandlerCrashError(Exception):
    """The request handler broke; the request still gets one failure answer (HAR-3)."""


def _run_handler(work: Callable[[], Answer]) -> Answer:
    """Run the handler, turning any way it breaks into HandlerCrashError."""
    try:
        return work()
    except Exception as exc:
        raise HandlerCrashError from exc


def _error(request_id: str, language: str, text: str) -> Answer:
    return plain(request_id, language, "failed", text).model_copy(update={"signal": "error"})


def _translate_auth_error(exc: Exception) -> HttpAuthError:
    if isinstance(exc, RateLimitedError):
        return HttpAuthError(HTTP_TOO_MANY_REQUESTS, "rate_limited")
    if isinstance(exc, FrontDoorUnavailableError):
        return HttpAuthError(HTTP_SERVICE_UNAVAILABLE, "unavailable")
    return HttpAuthError(HTTP_UNAUTHORIZED, "unauthorized")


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
            # An earlier version's erase list that does not open under this key.
            raise ConfigError(WRONG_KEY) from None
        self._clock: ClockPort = clock or SystemClock()
        self._custom_handler = handler
        self.in_flight = 0
        self.stopped = False
        self.records = RecordsService(self._store, self._clock)
        self.front_door = FrontDoor(self.records, self._clock)
        self.check_master_key()
        links = links or EngineLinks()
        self.registry = Registry(self.records)
        self.gate = Gate(self.registry, reviewed_tools=links.reviewed_tools)
        self.planner = Planner(self.registry)
        self.undo_notes = UndoNotes(self.records)
        self._engine_on = settings.engine.kind != "off"
        if self._engine_on and links.engine is None:
            raise ConfigError("HOMIE_ENGINE is on but this server has no engine to use")
        self.runner = Runner(self.records, self.registry, self._clock, tools=links.tools)
        parts = JobParts(
            records=self.records,
            registry=self.registry,
            gate=self.gate,
            runner=self.runner,
            engine=(links.engine if self._engine_on else None) or NoEngine(),
            clock=self._clock,
            log=log_line,
            patch_present=self.front_door.has,
        )
        self.desk = Desk(Jobs(parts, settings.engine.config))
        self.front_door.on_erase.append(self.desk.forget_home)

    def make_trial(self) -> None:
        """Mark this data folder as a trial home, which may use an online engine."""
        self.records.put_kv(SYSTEM_HOME, TRIAL_NAMESPACE, TRIAL_MARK, "1")

    def is_trial(self) -> bool:
        """Whether the trial command made this data folder."""
        return self.records.get_kv(SYSTEM_HOME, TRIAL_NAMESPACE, TRIAL_MARK) == "1"

    def waiting_approvals(self, caller: VerifiedCaller) -> list[Approval]:
        """What an approving phone is asked."""
        return self.desk.waiting(caller)

    def held_answers(self, caller: VerifiedCaller, *, consume: bool = True) -> list[Answer]:
        """Answers that became ready after the patch stopped listening, fitted to it now."""
        if not set(caller.parts) & OUTPUT_PARTS:
            return []
        target = DeliveryTarget(working_parts=caller.parts)
        return [deliver(a, target).patch_answer for a in self.desk.held(caller, consume=consume)]

    def handle_approval(self, caller: VerifiedCaller, approval: Approval) -> Answer:
        """Use a person's answer, and always answer the phone."""
        return self._answered(
            approval.approval_id, "en", lambda: self.desk.decide(caller, approval)
        )

    def _is_replay(self, caller: VerifiedCaller, collection: str, request_id: str) -> bool:
        """Whether this patch's request already saved its entry, so it is a repeat."""
        own = receipt_for(caller.home_id, caller.patch_id, request_id)
        entries = self.records.read(caller.home_id, collection)
        return any(entry.receipt_id == own for entry in entries)

    def _run_noted(
        self,
        caller: VerifiedCaller,
        decision: GateDecision,
        ability: ItemAbilitiesItem,
        run_input: RunInput,
        undo_key: str,
    ) -> RunResult:
        """Run the ability; a new add is noted before it is saved, an undo target taken first."""
        home_id = caller.home_id
        if ability.action == "collection.undo" and run_input.target_receipt_id:
            try:
                self.undo_notes.take(home_id, undo_key, run_input.target_receipt_id)
            except PortError:
                return RunResult(status="failed", reason="execution_error")
        if ability.action != "collection.add" or self._is_replay(
            caller, ability.collection, run_input.request_id
        ):
            return self.runner.run(decision, ability, run_input)
        # If the note fails, nothing is saved. If the add saves nothing, the note goes again;
        # one left behind names a change that is not there, and undo passes over it.
        own = receipt_for(home_id, caller.patch_id, run_input.request_id)
        try:
            noted = self.undo_notes.note(home_id, undo_key, own)
        except PortError:
            return RunResult(status="failed", reason="execution_error")
        result = self.runner.run(decision, ability, run_input)
        if noted and not result.added and result.status != "uncertain":
            self.undo_notes.drop(home_id, undo_key, own)
        return result

    def _run_pipeline(self, caller: VerifiedCaller, request: Request) -> Answer:
        """Understand the request, get it allowed, do it and answer, in that order."""
        target = DeliveryTarget(working_parts=caller.parts)
        if caller.approver:  # A device that only says yes to things can't ask for anything.
            return plain(request.request_id, request.language, "refused", ONLY_APPROVES)
        plan = self.planner.plan(caller.home_id, caller.parts, request)
        undoing = plan.ability is not None and plan.ability.action == "collection.undo"
        engine_wanted = plan.kind == "unsupported" and self._engine_on and request.text.strip()
        answer = self.desk.start(caller, request) if engine_wanted else None
        answer = self.desk.undo(caller, request) if undoing else answer
        if answer is not None:
            return deliver(answer, target).patch_answer
        if plan.kind != "match" or plan.ability is None or plan.phrase is None:
            raw = Answer(
                format="homie.answer/1",
                request_id=request.request_id,
                status="ask" if plan.kind == "ask" else "unsupported",
                spoken=plan.question,
                shown=plan.question,
                language=request.language,
            )
            return deliver(raw, target).patch_answer

        if plan.ability.action == "collection.add" and not fits(plan.phrase, plan.value):
            return too_long(request, target)
        undo_key = json.dumps([caller.patch_id, plan.item_id])
        previous = ""
        if plan.ability.action == "collection.undo":
            entries = self.records.read(caller.home_id, plan.ability.collection)
            receipts = (entry.receipt_id for entry in entries)
            previous = self.undo_notes.target(caller.home_id, undo_key, receipts)
        digest = compute_payload_digest(plan.item_id, plan.ability_id, plan.value, previous)
        now = self._clock.now(deadline_s=1.0)
        decision = self.gate.decide(
            GateRequest(
                home_id=caller.home_id,
                patch_parts=caller.parts,
                item_id=plan.item_id,
                ability_id=plan.ability_id,
                payload_digest=digest,
                now_s=now,
                private=plan.ability.about == "person",
                after_outside_text=False,
            )
        )
        run_input = RunInput(
            home_id=caller.home_id,
            item_id=plan.item_id,
            request_id=request.request_id,
            payload_digest=digest,
            value=plan.value,
            target_receipt_id=previous,
            patch_id=caller.patch_id,
        )
        result = self._run_noted(caller, decision, plan.ability, run_input, undo_key)
        if result.added:  # Something was added, so “undo” must now take this back.
            self.desk.changed_without_a_job(caller)
        raw = phrase_answer(request, plan.phrase, plan.value, result, caller.parts)
        return deliver(raw, target).patch_answer

    def handle_request(self, caller: VerifiedCaller, request: Request) -> Answer:
        """Pass the request along, and answer it exactly once, also when something breaks."""
        handler = self._custom_handler or self._run_pipeline
        return self._answered(
            request.request_id, request.language, lambda: handler(caller, request)
        )

    def _answered(self, request_id: str, language: str, work: Callable[[], Answer]) -> Answer:
        """Make sure of exactly one answer, whatever happens on the way."""
        if self.stopped:
            return _error(request_id, language, "Server is stopping.")
        self.in_flight += 1
        try:
            return _run_handler(work)
        except HandlerCrashError:
            return _error(request_id, language, "I couldn't do that.")
        finally:
            self.in_flight -= 1

    def check_master_key(self) -> None:
        """Refuse to start when the main key does not open the data already stored (APP-1).

        The first start writes a key mark, so a later start with another key is refused before
        any home is touched. An earlier version's folder has no mark: the key must open the
        homes this start names before the mark is written, or nothing changes.
        """
        try:
            if self.records.get_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK) is None:
                self._prove_key()
                self.records.put_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK, "1")
        except StorageCorruptError:
            raise ConfigError(WRONG_KEY) from None

    def _prove_key(self) -> None:
        if isinstance(self._store, SqlCipherStore) and not self._store.check_key(
            [home for home in self._homes if home], deadline_s=KEY_CHECK_S
        ):
            raise ConfigError(UNPROVED_KEY)

    def stop(self) -> None:
        """Refuse new requests from now on."""
        self.stopped = True

    def _pair_cb(self, msg: Pair, source: str) -> tuple[str, str]:
        try:
            result = self.front_door.pair(msg, source=source)
        except (UnauthorizedError, RateLimitedError, FrontDoorUnavailableError) as exc:
            raise _translate_auth_error(exc) from None
        return result.patch_id, result.token

    def _verify_cb(self, token: str, source: str) -> object:
        """Ask the front door who is calling, and turn a refusal into a web status."""
        try:
            return self.front_door.verify(token, source=source)
        except (UnauthorizedError, RateLimitedError, FrontDoorUnavailableError) as exc:
            raise _translate_auth_error(exc) from None

    def _hello_cb(self, caller: object, hello: Hello) -> object:
        try:
            return self.front_door.update_parts(
                cast("VerifiedCaller", caller), list(hello.working_parts)
            )
        except FrontDoorError as exc:
            raise _translate_auth_error(exc) from None

    def _waiting_cb(self, caller: object) -> list[Answer | Approval]:
        known = cast("VerifiedCaller", caller)
        return [*self.held_answers(known, consume=False), *self.waiting_approvals(known)]

    def web_app(self) -> web.Application:
        """Build the web application that serves pairing, health and the patch socket."""
        if self._engine_on and not self.is_trial():
            raise ConfigError("an online HOMIE_ENGINE serves only a trial home")
        return build_web_app(
            WebCallbacks(
                pair=self._pair_cb,
                verify=self._verify_cb,
                on_hello=self._hello_cb,
                on_request=lambda c, r: self.handle_request(cast("VerifiedCaller", c), r),
                on_stop=self.stop,
                on_approval=lambda c, a: self.handle_approval(cast("VerifiedCaller", c), a),
                waiting=self._waiting_cb,
                on_sent=lambda c, a: self.desk.ack_held(cast("VerifiedCaller", c), a.request_id),
            )
        )


def run_cli(
    argv: Sequence[str],
    env: Mapping[str, str],
    *,
    serve: ServeFn | None = None,
) -> None:
    """Start the server issuing pairing codes, or make one owner change and exit."""
    parser = argparse.ArgumentParser(prog="homie")
    parser.add_argument("--setup", action="store_true", help="make the main key file, then stop")
    parser.add_argument("--issue-code", dest="issue_codes", action="append", default=[])
    parser.add_argument("--approver-code", dest="approver_codes", action="append", default=[])
    parser.add_argument("--make-trial", action="store_true", help="only for an empty data folder")
    parser.add_argument("--codes", type=int, default=1, help="how many codes for each home named")
    parser.add_argument("--home", default="")
    parser.add_argument("--install", default="", metavar="ITEM_JSON")
    parser.add_argument("--switch-on", dest="switch_on", default="", metavar="ITEM_ID")
    args = parser.parse_args(list(argv))
    if args.setup:
        set_up(env)
        return
    if not 1 <= args.codes <= MAX_CODES:
        raise ConfigError(f"--codes must be between 1 and {MAX_CODES}")
    settings = load_settings(env)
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
            code = runtime.front_door.issue_code(home_id)
            sys.stdout.write(f"PAIRING_CODE home={home_id} code={code}\n")
    for home_id in filter(None, (str(home).strip() for home in args.approver_codes)):
        code = runtime.front_door.issue_code(home_id, approver=True)
        sys.stdout.write(f"APPROVER_CODE home={home_id} code={code}\n")
    sys.stdout.flush()
    (serve or web.run_app)(runtime.web_app(), host=settings.host, port=settings.port)
