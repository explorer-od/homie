"""What the web server asks of the front door, and tells of each answer (DOR-1)."""

from typing import cast

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from harness.adapters.web.http_server import (
    HTTP_SERVICE_UNAVAILABLE,
    HTTP_TOO_MANY_REQUESTS,
    HTTP_UNAUTHORIZED,
    HttpAuthError,
)
from harness.app.desk import Desk
from harness.front_door.door import (
    FrontDoor,
    FrontDoorError,
    FrontDoorUnavailableError,
    RateLimitedError,
    VerifiedCaller,
)


def _translate_auth_error(exc: Exception) -> HttpAuthError:
    if isinstance(exc, RateLimitedError):
        return HttpAuthError(HTTP_TOO_MANY_REQUESTS, "rate_limited")
    if isinstance(exc, FrontDoorUnavailableError):
        return HttpAuthError(HTTP_SERVICE_UNAVAILABLE, "unavailable")
    return HttpAuthError(HTTP_UNAUTHORIZED, "unauthorized")


class WebDoor:
    """The front door as the web server sees it."""

    def __init__(self, front_door: FrontDoor, desk: Desk) -> None:
        self._front_door = front_door
        self._desk = desk

    def pair(self, msg: Pair, source: str) -> tuple[str, str]:
        """Trade a pairing code for the new patch's id and key."""
        try:
            result = self._front_door.pair(msg, source=source)
        except FrontDoorError as exc:
            raise _translate_auth_error(exc) from None
        return result.patch_id, result.token

    def verify(self, token: str, source: str) -> object:
        """Return who a key belongs to."""
        try:
            return self._front_door.verify(token, source=source)
        except FrontDoorError as exc:
            raise _translate_auth_error(exc) from None

    def hello(self, caller: object, hello: Hello) -> object:
        """Take in which parts of the patch work now."""
        try:
            return self._front_door.update_parts(
                cast("VerifiedCaller", caller), list(hello.working_parts)
            )
        except FrontDoorError as exc:
            raise _translate_auth_error(exc) from None

    def sent(self, caller: object, answer: Answer) -> None:
        """An answer went out, so it is no longer kept for the patch."""
        known = cast("VerifiedCaller", caller)
        self._desk.ack_held(known, answer.request_id)
