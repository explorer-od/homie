"""Front door: pairing, key verification, revocation, and rate limiting (stub)."""

from dataclasses import dataclass

from contracts.generated.homie_pair_1 import Pair
from harness.ports.clock import ClockPort
from harness.records.service import RecordsService


class FrontDoorError(Exception):
    """Base error for front door authentication."""


class UnauthorizedError(FrontDoorError):
    """Uniform refusal for invalid key, revoked patch, or invalid code."""


class RateLimitedError(FrontDoorError):
    """Raised when repeated wrong attempts trigger backoff for one source."""


class FrontDoorUnavailableError(FrontDoorError):
    """Raised when the key store cannot be read."""


@dataclass(frozen=True)
class VerifiedCaller:
    """Identity resolved strictly from a verified patch key."""

    home_id: str
    patch_id: str
    label: str
    parts: tuple[str, ...]


@dataclass(frozen=True)
class PairingResult:
    """Credentials returned once when a patch pairs."""

    patch_id: str
    token: str
    home_id: str


class FrontDoor:
    """Owns pairing codes, patch keys, revocation, and per-source rate limits (stub)."""

    def __init__(
        self,
        records: RecordsService,
        clock: ClockPort,
        *,
        code_ttl_s: float = 300.0,
        max_failures: int = 3,
        lockout_s: float = 60.0,
    ) -> None:
        self._records = records
        self._clock = clock
        self._code_ttl_s = code_ttl_s
        self._max_failures = max_failures
        self._lockout_s = lockout_s

    def issue_code(self, home_id: str) -> str:
        raise NotImplementedError

    def pair(self, msg: Pair) -> PairingResult:
        raise NotImplementedError

    def verify(self, token: str, *, source: str = "default") -> VerifiedCaller:
        raise NotImplementedError

    def update_parts(self, caller: VerifiedCaller, parts: list[str]) -> VerifiedCaller:
        raise NotImplementedError

    def remove(self, home_id: str, patch_id: str) -> bool:
        raise NotImplementedError
