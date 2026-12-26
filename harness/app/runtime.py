"""Homie runtime wiring (APP-1, APP-2, HAR-3)."""

import argparse
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import cast

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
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
from harness.app.settings import ConfigError, Settings, load_settings
from harness.front_door.door import (
    SYSTEM_HOME,
    FrontDoor,
    FrontDoorError,
    FrontDoorUnavailableError,
    RateLimitedError,
    UnauthorizedError,
    VerifiedCaller,
)
from harness.ports.clock import ClockPort
from harness.ports.errors import StorageCorruptError, StorageError
from harness.ports.storage import StorePort
from harness.records.service import RecordsService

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


class HandlerCrashError(Exception):
    """The request handler broke; the request still gets one failure answer (HAR-3)."""


def _run_handler(handler: RequestHandler, caller: VerifiedCaller, request: Request) -> Answer:
    """Run the handler, turning any way it breaks into HandlerCrashError."""
    try:
        return handler(caller, request)
    except Exception as exc:
        raise HandlerCrashError from exc


def _default_handler(_caller: VerifiedCaller, request: Request) -> Answer:
    return Answer(
        format="homie.answer/1",
        request_id=request.request_id,
        status="unsupported",
        spoken="I can't do that yet.",
        shown="I can't do that yet.",
        signal="ask",
        language=request.language,
    )


def _translate_auth_error(exc: Exception) -> HttpAuthError:
    if isinstance(exc, RateLimitedError):
        return HttpAuthError(HTTP_TOO_MANY_REQUESTS, "rate_limited")
    if isinstance(exc, FrontDoorUnavailableError):
        return HttpAuthError(HTTP_SERVICE_UNAVAILABLE, "unavailable")
    return HttpAuthError(HTTP_UNAUTHORIZED, "unauthorized")


class HomieRuntime:
    """Wires settings, records, front door, and request handling."""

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
        self._handler: RequestHandler = handler or _default_handler
        self.in_flight = 0
        self.stopped = False
        self.records = RecordsService(self._store, self._clock)
        self.front_door = FrontDoor(self.records, self._clock)
        self.check_master_key()

    def handle_request(self, caller: VerifiedCaller, request: Request) -> Answer:
        """Answer the request once, with a failure answer when stopping or the handler breaks."""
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
            return _run_handler(self._handler, caller, request)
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


def run_cli(
    argv: Sequence[str],
    env: Mapping[str, str],
    *,
    serve: ServeFn | None = None,
) -> None:
    """Start the Homie server, optionally issuing a bootstrap pairing code."""
    parser = argparse.ArgumentParser(prog="homie")
    parser.add_argument("--issue-code", dest="issue_code", default="")
    args = parser.parse_args(list(argv))
    settings = load_settings(env)
    home_id = str(args.issue_code).strip() or settings.bootstrap_home
    runtime = HomieRuntime(settings, homes=(home_id,))
    runtime.check_master_key()
    if home_id:
        code = runtime.front_door.issue_code(home_id)
        sys.stdout.write(f"PAIRING_CODE home={home_id} code={code}\n")
        sys.stdout.flush()
    (serve or web.run_app)(runtime.web_app(), host=settings.host, port=settings.port)
