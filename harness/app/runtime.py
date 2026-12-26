"""Homie runtime wiring: front door, planner, gate, runner, and delivery (APP-1, APP-2, HAR-3)."""

import argparse
import json
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import cast

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem, ItemAbilitiesItemPhrasesItem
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
from harness.app.list_reply import LINE_MAX, SPOKEN_MAX, fit_list
from harness.app.settings import ConfigError, Settings, load_settings
from harness.app.undo_notes import UndoNotes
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
from harness.runner.runner import RunInput, Runner, RunResult, receipt_for

KEY_MARK_NAMESPACE = "key_mark"
KEY_MARK = "main_key"
KEY_CHECK_S = 2.0
WRONG_KEY = "HOMIE_MASTER_KEY does not open the data already in HOMIE_DATA_DIR"
UNPROVED_KEY = (
    "HOMIE_MASTER_KEY cannot be checked against the data already in HOMIE_DATA_DIR: "
    "name one of its homes with HOMIE_BOOTSTRAP_HOME or --issue-code"
)

RequestHandler = Callable[[VerifiedCaller, Request], Answer]
ServeFn = Callable[..., None]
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
        homes: Sequence[str] = (),
    ) -> None:
        self.settings = settings
        self._homes = (SYSTEM_HOME, settings.bootstrap_home, *homes)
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
        self.registry = Registry(self.records)
        self.gate = Gate(self.registry)
        self.runner = Runner(self.records, self.registry, self._clock)
        self.planner = Planner(self.registry)
        self.undo_notes = UndoNotes(self.records)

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
        # If the note fails, nothing is saved. If the add then saves nothing, the note goes
        # again; should that fail, or the process stop before the add, the note names a
        # change that is not there, and undo passes over it.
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
        text = _reply_text(plan.phrase, plan.value, result)
        spoken, lines = fit_list(text, result.lines, request.language, caller.parts)
        raw = Answer(
            format="homie.answer/1",
            request_id=request.request_id,
            status="done" if result.status == "done" else "failed",
            spoken=spoken,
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
        reads it and a different key is refused before any home is touched. A folder from an
        earlier version has no mark but may hold homes: the key must open the files of the
        homes this start names before the mark is written, and nothing changes if it does not.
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


def _read_item(parser: argparse.ArgumentParser, raw_path: str) -> Item:
    """Read and check an item file, refusing it by name without echoing its contents."""
    try:
        text = Path(raw_path).read_text(encoding="utf-8")
    except OSError:
        parser.error(f"--install: cannot read {raw_path}")
    try:
        return Item.model_validate(json.loads(text))
    except ValueError:
        parser.error(f"--install: not a homie.item/1 item: {raw_path}")


def _owner_change(
    parser: argparse.ArgumentParser, args: argparse.Namespace, runtime: HomieRuntime
) -> None:
    """Install an item switched off (REG-1) and/or switch one on, for one home."""
    if args.issue_codes:
        parser.error("--install or --switch-on runs on its own; start the server separately")
    home_id = str(args.home).strip() or runtime.settings.bootstrap_home
    if not home_id:
        parser.error("--home is needed for --install and --switch-on (or HOMIE_BOOTSTRAP_HOME)")
    if args.install:
        item = _read_item(parser, args.install)
        runtime.registry.install(home_id, item)
        sys.stdout.write(f"INSTALLED home={home_id} item={item.id} state=off\n")
    if args.switch_on:
        if not runtime.registry.switch_on(home_id, args.switch_on):
            parser.error(f"--switch-on: no item {args.switch_on} is installed in home {home_id}")
        sys.stdout.write(f"SWITCHED_ON home={home_id} item={args.switch_on}\n")
    sys.stdout.flush()


def run_cli(
    argv: Sequence[str],
    env: Mapping[str, str],
    *,
    serve: ServeFn | None = None,
) -> None:
    """Start the Homie server issuing pairing codes, or make one owner change and exit."""
    parser = argparse.ArgumentParser(prog="homie")
    parser.add_argument("--issue-code", dest="issue_codes", action="append", default=[])
    parser.add_argument("--home", default="")
    parser.add_argument("--install", default="", metavar="ITEM_JSON")
    parser.add_argument("--switch-on", dest="switch_on", default="", metavar="ITEM_ID")
    args = parser.parse_args(list(argv))
    settings = load_settings(env)
    homes = [str(home).strip() for home in args.issue_codes] or [settings.bootstrap_home]
    named = tuple(filter(None, (*homes, str(args.home or "").strip())))
    runtime = HomieRuntime(settings, homes=named)
    runtime.check_master_key()
    if args.install or args.switch_on:
        _owner_change(parser, args, runtime)
        return
    for home_id in filter(None, homes):
        code = runtime.front_door.issue_code(home_id)
        sys.stdout.write(f"PAIRING_CODE home={home_id} code={code}\n")
    sys.stdout.flush()
    (serve or web.run_app)(runtime.web_app(), host=settings.host, port=settings.port)
