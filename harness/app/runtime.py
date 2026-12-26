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
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItemPhrasesItem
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
from harness.app.keys import ConfigError, confirm_key, create_key_file
from harness.app.settings import Settings, load_settings
from harness.delivery.delivery import DeliveryTarget, deliver
from harness.front_door.door import (
    KEY_LIST,
    SYSTEM_HOME,
    FrontDoor,
    FrontDoorError,
    FrontDoorUnavailableError,
    RateLimitedError,
    UnauthorizedError,
    VerifiedCaller,
)
from harness.gate.gate import Gate, GateRequest, compute_payload_digest
from harness.planner.planner import Planner
from harness.ports.clock import ClockPort
from harness.ports.errors import StorageCorruptError
from harness.ports.storage import StorePort
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import RunInput, Runner, RunResult, receipt_for

RequestHandler = Callable[[VerifiedCaller, Request], Answer]
ServeFn = Callable[..., None]
UNDO_NAMESPACE = "undo_target"
MAX_CODES = 20


def _reply_text(phrase: ItemAbilitiesItemPhrasesItem, value: str, result: RunResult) -> str:
    if result.status != "done":
        template = phrase.reply_failed
    elif result.reason == "exists":
        template = phrase.reply_exists
    else:
        template = phrase.reply_done
    return template.replace("{entry}", value)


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
    ) -> None:
        self.settings = settings
        self._store: StorePort = store or SqlCipherStore(settings.data_dir, settings.master_key)
        self._clock: ClockPort = clock or SystemClock()
        self._custom_handler = handler
        self.in_flight = 0
        self.stopped = False
        self.records = RecordsService(self._store, self._clock)
        self.front_door = FrontDoor(self.records, self._clock)
        self.registry = Registry(self.records)
        self.gate = Gate(self.registry)
        self.runner = Runner(self.records, self.registry, self._clock)
        self.planner = Planner(self.registry)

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

        undo_key = json.dumps([caller.patch_id, plan.item_id])
        target_receipt_id = self.records.get_kv(caller.home_id, UNDO_NAMESPACE, undo_key) or ""
        digest = compute_payload_digest(
            plan.item_id, plan.ability_id, plan.value, target_receipt_id
        )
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
            target_receipt_id=target_receipt_id,
            patch_id=caller.patch_id,
        )
        result = self.runner.run(decision, plan.ability, run_input)
        own = receipt_for(caller.home_id, caller.patch_id, request.request_id)
        # A new change, or this patch retrying its own request after a lost answer, is the
        # change its next undo means. A duplicate from another request never is.
        if result.receipt_id and (result.added or result.receipt_id == own):
            self.records.put_kv(caller.home_id, UNDO_NAMESPACE, undo_key, result.receipt_id)
        text = _reply_text(plan.phrase, plan.value, result)
        raw = Answer(
            format="homie.answer/1",
            request_id=request.request_id,
            status="done" if result.status == "done" else "failed",
            spoken=text,
            shown=text,
            lines=list(result.lines),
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
        """Refuse to start when the main key does not open the data already stored (APP-1)."""
        try:
            self.records.get_kv(SYSTEM_HOME, KEY_LIST, "")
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


def _set_up(env: Mapping[str, str]) -> None:
    """Make the main key file if it isn't there yet."""
    path = env.get("HOMIE_MASTER_KEY_FILE", "").strip()
    if not path:
        raise ConfigError("HOMIE_MASTER_KEY_FILE must say where the key goes")
    if create_key_file(Path(path)):
        sys.stdout.write(
            f"Made a new main key at {path}. Keep a copy somewhere else: "
            "without it the stored data cannot be read.\n"
        )
    else:
        sys.stdout.write(f"A main key already exists at {path}. It was not changed.\n")


def _switch_on(runtime: HomieRuntime, home_id: str, paths: Sequence[Path]) -> None:
    """Install and switch on for this home what the owner's settings name (REG-1)."""
    for path in paths:
        try:
            item = Item.model_validate(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            raise ConfigError(f"HOMIE_SWITCH_ON: {path} is not a readable item") from None
        runtime.registry.install(home_id, item)
        runtime.registry.switch_on(home_id, item.id)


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
        _set_up(env)
        return
    if not 1 <= args.codes <= MAX_CODES:
        raise ConfigError(f"--codes must be between 1 and {MAX_CODES}")
    settings = load_settings(env)
    runtime = HomieRuntime(settings)
    # Look at the stored data first: the mark must never be made from a key that can't open it.
    runtime.check_master_key()
    confirm_key(settings.data_dir, settings.master_key)
    if args.install or args.switch_on:
        _owner_change(parser, args, runtime)
        return
    homes = [str(home).strip() for home in args.issue_codes] or [settings.bootstrap_home]
    for home_id in filter(None, homes):
        _switch_on(runtime, home_id, settings.switch_on)
        for _ in range(args.codes):
            code = runtime.front_door.issue_code(home_id)
            sys.stdout.write(f"PAIRING_CODE home={home_id} code={code}\n")
    sys.stdout.flush()
    (serve or web.run_app)(runtime.web_app(), host=settings.host, port=settings.port)
