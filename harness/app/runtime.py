"""Homie runtime wiring (APP-1, APP-2, HAR-3)."""

from collections.abc import Callable
from typing import cast

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.adapters.clock.system_clock import SystemClock
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.adapters.web.http_server import WebCallbacks, build_web_app
from harness.app.settings import Settings
from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.ports.clock import ClockPort
from harness.ports.storage import StorePort
from harness.records.service import RecordsService
from harness.registry.registry import Registry

RequestHandler = Callable[[VerifiedCaller, Request], Answer]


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


class HomieRuntime:
    """Wires settings, records, front door, and request handling."""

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
        self._handler: RequestHandler = handler or _default_handler
        self.in_flight = 0
        self.stopped = False
        self.records = RecordsService(self._store, self._clock)
        self.front_door = FrontDoor(self.records, self._clock)
        self.registry = Registry(self.records)

    def handle_request(self, caller: VerifiedCaller, request: Request) -> Answer:
        self.in_flight += 1
        try:
            return self._handler(caller, request)
        except Exception:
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

    def stop(self) -> None:
        self.stopped = True

    def _pair_cb(self, msg: Pair) -> tuple[str, str]:
        result = self.front_door.pair(msg)
        return result.patch_id, result.token

    def _verify_cb(self, token: str, source: str) -> object:
        return self.front_door.verify(token, source=source)

    def _hello_cb(self, caller: object, hello: Hello) -> object:
        return self.front_door.update_parts(
            cast("VerifiedCaller", caller), list(hello.working_parts)
        )

    def _request_cb(self, caller: object, req: Request) -> Answer:
        return self.handle_request(cast("VerifiedCaller", caller), req)

    def web_app(self) -> web.Application:
        callbacks = WebCallbacks(
            pair=self._pair_cb,
            verify=self._verify_cb,
            on_hello=self._hello_cb,
            on_request=self._request_cb,
            on_stop=self.stop,
        )
        return build_web_app(callbacks)
