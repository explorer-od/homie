"""Homie runtime wiring: front door, planner, gate, runner, and delivery (APP-1, APP-2, HAR-3)."""

import argparse
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_item_1 import ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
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
from harness.app.keys import ConfigError, confirm_key
from harness.app.owner import owner_change, set_up, switch_on
from harness.app.settings import Settings, load_settings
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
from harness.ports.engine import EnginePort
from harness.ports.errors import PortError, StorageCorruptError
from harness.ports.storage import StorePort
from harness.ports.tools import ToolPort
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import RunInput, Runner, RunResult, receipt_for

KEY_MARK_NAMESPACE = "key_mark"
KEY_MARK = "main_key"

RequestHandler = Callable[[VerifiedCaller, Request], Answer]


@dataclass(frozen=True)
class EngineLinks:
    """The engine and the tool connections, when the server has them."""

    engine: EnginePort | None = None
    tools: ToolPort | None = None


ServeFn = Callable[..., None]
UNDO_NAMESPACE = "undo_target"
MAX_CODES = 20
LINE_MAX = 200  # homie.answer/1 lines item max_length
SPOKEN_MAX = 300  # homie.answer/1 spoken max_length
# Said instead of saving an entry too long to show; English when the language has none.
_TOO_LONG = {
    "en": "That is too long to save.",
    "hi": "यह सहेजने के लिए बहुत लंबा है.",
    "mr": "हे जतन करण्यासाठी खूप लांब आहे.",
}


def _reply_text(phrase: ItemAbilitiesItemPhrasesItem, value: str, result: RunResult) -> str:
    if result.status != "done":
        template = phrase.reply_failed
    elif result.reason == "exists":
        template = phrase.reply_exists
    else:
        template = phrase.reply_done
    return template.replace("{entry}", value)


def _fits(phrase: ItemAbilitiesItemPhrasesItem, value: str) -> bool:
    """Whether an entry can be shown as one list line and said in every reply it gets."""
    replies = (phrase.reply_done, phrase.reply_exists, phrase.reply_failed)
    longest = max(len(reply.replace("{entry}", value)) for reply in replies)
    return len(value) <= LINE_MAX and longest <= SPOKEN_MAX


def _shown_line(value: str) -> str:
    """Cut a stored value longer than one list line, so a list from older data still shows."""
    return value if len(value) <= LINE_MAX else value[: LINE_MAX - 1] + "\u2026"


def _too_long(request: Request, target: DeliveryTarget) -> Answer:
    language = request.language.split("-", maxsplit=1)[0]
    text = _TOO_LONG.get(language, _TOO_LONG["en"])
    raw = Answer(
        format="homie.answer/1",
        request_id=request.request_id,
        status="failed",
        spoken=text,
        shown=text,
        language=request.language,
    )
    return deliver(raw, target).patch_answer


class HandlerCrashError(Exception):
    """The request handler broke; the request still gets one failure answer (HAR-3)."""


def _run_handler(handler: RequestHandler, caller: VerifiedCaller, request: Request) -> Answer:
    """Run the handler, turning any way it breaks into HandlerCrashError."""
    try:
        return handler(caller, request)
    except Exception as exc:
        raise HandlerCrashError from exc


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
        self._store: StorePort = store or SqlCipherStore(settings.data_dir, settings.master_key)
        self._clock: ClockPort = clock or SystemClock()
        self._custom_handler = handler
        self.in_flight = 0
        self.stopped = False
        self.records = RecordsService(self._store, self._clock)
        self.front_door = FrontDoor(self.records, self._clock)
        self.check_master_key()
        self.registry = Registry(self.records)
        self.gate = Gate(self.registry)
        self.runner = Runner(self.records, self.registry, self._clock)
        self.planner = Planner(self.registry)
        self._links = links or EngineLinks()

    def make_trial(self) -> None:
        """Mark this data folder as a trial home, which may use an online engine."""
        raise NotImplementedError

    def waiting_approvals(self, caller: VerifiedCaller) -> list[Approval]:
        """What an approving phone is asked."""
        raise NotImplementedError

    def handle_approval(self, caller: VerifiedCaller, approval: Approval) -> Answer:
        """Use a person's answer."""
        raise NotImplementedError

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
        """Run the ability; a new add is noted as the undo target before it is saved."""
        if ability.action != "collection.add" or self._is_replay(
            caller, ability.collection, run_input.request_id
        ):
            return self.runner.run(decision, ability, run_input)
        # If the note fails, nothing is saved. If the add then saves nothing, the note goes
        # back; should that fail too, the note names a change that is not there, so undo
        # takes nothing rather than an older entry.
        own = receipt_for(caller.home_id, caller.patch_id, run_input.request_id)
        try:
            self.records.put_kv(caller.home_id, UNDO_NAMESPACE, undo_key, own)
        except PortError:
            return RunResult(status="failed", reason="execution_error")
        result = self.runner.run(decision, ability, run_input)
        if not result.added and result.status != "uncertain":
            self.records.put_kv(
                caller.home_id, UNDO_NAMESPACE, undo_key, run_input.target_receipt_id
            )
        return result

    def _run_pipeline(self, caller: VerifiedCaller, request: Request) -> Answer:
        target = DeliveryTarget(working_parts=caller.parts)
        plan = self.planner.plan(caller.home_id, caller.parts, request)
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

        if plan.ability.action == "collection.add" and not _fits(plan.phrase, plan.value):
            return _too_long(request, target)
        undo_key = json.dumps([caller.patch_id, plan.item_id])
        previous = self.records.get_kv(caller.home_id, UNDO_NAMESPACE, undo_key) or ""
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
                private=False,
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
        lines = [_shown_line(line) for line in result.lines]
        text = _reply_text(plan.phrase, plan.value, result)
        raw = Answer(
            format="homie.answer/1",
            request_id=request.request_id,
            status="done" if result.status == "done" else "failed",
            spoken=text,
            shown=text,
            lines=lines,
            receipt_id=result.receipt_id,
            language=request.language,
        )
        return deliver(raw, target).patch_answer

    def handle_request(self, caller: VerifiedCaller, request: Request) -> Answer:
        """Answer every request once, with a failure answer when stopping or anything breaks."""
        if self.stopped:
            return Answer(
                format="homie.answer/1",
                request_id=request.request_id,
                status="failed",
                spoken="Server is stopping.",
                shown="Server is stopping.",
                signal="error",
                language=request.language,
            )
        self.in_flight += 1
        try:
            handler = self._custom_handler or self._run_pipeline
            return _run_handler(handler, caller, request)
        except HandlerCrashError:
            return Answer(
                format="homie.answer/1",
                request_id=request.request_id,
                status="failed",
                spoken="I couldn't do that.",
                shown="I couldn't do that.",
                signal="error",
                language=request.language,
            )
        finally:
            self.in_flight -= 1

    def check_master_key(self) -> None:
        """Refuse to start when the main key does not open the data already stored (APP-1).

        The first start writes a key mark before anything else is stored, so every later start
        reads it and a different key is refused before any home is touched.
        """
        try:
            if self.records.get_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK) is None:
                self.records.put_kv(SYSTEM_HOME, KEY_MARK_NAMESPACE, KEY_MARK, "1")
        except StorageCorruptError:
            raise ConfigError(
                "HOMIE_MASTER_KEY is not the key that opens the data in HOMIE_DATA_DIR"
            ) from None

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

    def _request_cb(self, caller: object, req: Request) -> Answer:
        return self.handle_request(cast("VerifiedCaller", caller), req)

    def web_app(self) -> web.Application:
        """Build the web application that serves pairing, health and the patch socket."""
        callbacks = WebCallbacks(
            pair=self._pair_cb,
            verify=self._verify_cb,
            on_hello=self._hello_cb,
            on_request=self._request_cb,
            on_stop=self.stop,
        )
        return build_web_app(callbacks)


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
    runtime = HomieRuntime(settings)
    # Look at the stored data first: the mark must never be made from a key that can't open it.
    runtime.check_master_key()
    confirm_key(settings.data_dir, settings.master_key)
    if args.install or args.switch_on:
        owner_change(parser, args, runtime.registry, settings.bootstrap_home)
        return
    homes = [str(home).strip() for home in args.issue_codes] or [settings.bootstrap_home]
    for home_id in filter(None, homes):
        switch_on(runtime.registry, home_id, settings.switch_on)
        for _ in range(args.codes):
            code = runtime.front_door.issue_code(home_id)
            sys.stdout.write(f"PAIRING_CODE home={home_id} code={code}\n")
    sys.stdout.flush()
    (serve or web.run_app)(runtime.web_app(), host=settings.host, port=settings.port)
