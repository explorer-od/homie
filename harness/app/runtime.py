"""Homie runtime wiring (stub for red commit)."""

from collections.abc import Callable

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request
from harness.app.settings import Settings
from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.ports.clock import ClockPort
from harness.ports.storage import StorePort
from harness.records.service import RecordsService

RequestHandler = Callable[[VerifiedCaller, Request], Answer]


class HomieRuntime:
    """Wires settings, records, front door, and request handling (stub)."""

    def __init__(
        self,
        settings: Settings,
        *,
        store: StorePort | None = None,
        clock: ClockPort | None = None,
        handler: RequestHandler | None = None,
    ) -> None:
        self.settings = settings
        self._store = store
        self._clock = clock
        self._handler = handler
        self.in_flight = 0
        self.stopped = False
        self.records: RecordsService
        self.front_door: FrontDoor

    def handle_request(self, caller: VerifiedCaller, request: Request) -> Answer:
        raise NotImplementedError

    def stop(self) -> None:
        raise NotImplementedError

    def web_app(self) -> web.Application:
        raise NotImplementedError
