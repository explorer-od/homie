"""What the web server asks of the front door, and tells of each answer (DOR-1, HAR-3)."""

from collections.abc import Callable
from typing import cast

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.web.http_server import (
    HTTP_CONFLICT,
    HTTP_SERVICE_UNAVAILABLE,
    HTTP_TOO_MANY_REQUESTS,
    HTTP_UNAUTHORIZED,
    HttpAuthError,
)
from harness.app.desk import Desk
from harness.app.request_log import RequestLog
from harness.front_door.door import (
    FrontDoor,
    FrontDoorError,
    FrontDoorUnavailableError,
    NameTakenError,
    RateLimitedError,
    VerifiedCaller,
)
from harness.ports.errors import PortError


def _translate_auth_error(exc: Exception) -> HttpAuthError:
    if isinstance(exc, NameTakenError):
        return HttpAuthError(HTTP_CONFLICT, "name_taken")
    if isinstance(exc, RateLimitedError):
        return HttpAuthError(HTTP_TOO_MANY_REQUESTS, "rate_limited")
    if isinstance(exc, FrontDoorUnavailableError):
        return HttpAuthError(HTTP_SERVICE_UNAVAILABLE, "unavailable")
    return HttpAuthError(HTTP_UNAUTHORIZED, "unauthorized")


class WebDoor:
    """The front door as the web server sees it."""

    def __init__(self, front_door: FrontDoor, desk: Desk, told: RequestLog) -> None:
        self._front_door = front_door
        self._desk = desk
        self._told = told
        self.on_sent_schedule: Callable[[str, str], bool] = lambda _h, _s: False

    def _refused(self, step: str, exc: FrontDoorError) -> HttpAuthError:
        refusal = _translate_auth_error(exc)
        # The front door tells the caller nothing more; the log names what it could not read.
        behind = type(exc.__context__).__name__ if isinstance(exc.__context__, PortError) else ""
        self._told.door_refused(step, refusal.code, behind)
        return refusal

    def pair(self, msg: Pair, source: str) -> tuple[str, str]:
        """Trade a pairing code for the new patch's id and key."""
        try:
            result = self._front_door.pair(msg, source=source)
        except FrontDoorError as exc:
            raise self._refused("pair", exc) from None
        return result.patch_id, result.token

    def verify(self, token: str, source: str) -> object:
        """Return who a key belongs to."""
        try:
            return self._front_door.verify(token, source=source)
        except FrontDoorError as exc:
            raise self._refused("key", exc) from None

    def hello(self, caller: object, hello: Hello) -> object:
        """Take in which parts of the patch work now."""
        try:
            return self._front_door.update_parts(
                cast("VerifiedCaller", caller), list(hello.working_parts)
            )
        except FrontDoorError as exc:
            raise self._refused("hello", exc) from None

    def sent(self, caller: object, answer: Answer, message: str = "") -> None:
        """An answer went out, so it is no longer kept for the patch."""
        known = cast("VerifiedCaller", caller)
        self._desk.ack_held(known, answer.request_id)
        self.on_sent_schedule(known.home_id, answer.request_id)
        self._told.trail(known, message or answer.request_id).say("answer.sent")

    def lost(self, caller: object, message: str, error: str) -> None:
        """The patch or phone was gone before what it should have got."""
        trail = self._told.trail(cast("VerifiedCaller", caller), message)
        trail.say("answer.lost", error=error)

    def failed(self, caller: object, message: str, error: str) -> None:
        """A message could not be read or handled, and got this failure answer."""
        known = cast("VerifiedCaller", caller)
        trail = self._told.trail(known, message)
        trail.say("message.failed", patch=known.patch_id, error=error)
