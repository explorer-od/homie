"""Front door: pairing, key verification, revocation, and rate limiting (DOR-1..5)."""

import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass

from contracts.generated.homie_pair_1 import Pair
from harness.ports.clock import ClockPort
from harness.ports.errors import PortError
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


@dataclass(frozen=True)
class _CodeEntry:
    home_id: str
    expires_at: float


class FrontDoor:
    """Owns pairing codes, patch keys, revocation, and per-source rate limits."""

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
        self._codes: dict[str, _CodeEntry] = {}
        self._index: dict[str, tuple[str, str]] = {}
        self._failures: dict[str, tuple[int, float]] = {}

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def issue_code(self, home_id: str) -> str:
        now = self._clock.now(deadline_s=1.0)
        code = f"PAIR-{secrets.token_hex(4).upper()}"
        self._codes[code] = _CodeEntry(home_id=home_id, expires_at=now + self._code_ttl_s)
        return code

    def pair(self, msg: Pair) -> PairingResult:
        now = self._clock.now(deadline_s=1.0)
        entry = self._codes.pop(msg.code, None)
        if entry is None or now > entry.expires_at:
            raise UnauthorizedError("unauthorized")
        patch_id = f"patch-{secrets.token_hex(6)}"
        token = secrets.token_urlsafe(24)
        digest = self._digest(token)
        payload = json.dumps({"label": msg.label, "parts": list(msg.parts), "digest": digest})
        self._records.put_kv(entry.home_id, "patches", patch_id, payload)
        self._index[digest] = (entry.home_id, patch_id)
        return PairingResult(patch_id=patch_id, token=token, home_id=entry.home_id)

    def _check_rate_limit(self, source: str, now: float) -> None:
        _count, until = self._failures.get(source, (0, 0.0))
        if until > now:
            raise RateLimitedError("too many failed attempts")
        if until and now >= until:
            self._failures.pop(source, None)

    def _record_failure(self, source: str, now: float) -> None:
        count, _ = self._failures.get(source, (0, 0.0))
        count += 1
        until = now + self._lockout_s if count >= self._max_failures else 0.0
        self._failures[source] = (count, until)

    def verify(self, token: str, *, source: str = "default") -> VerifiedCaller:
        now = self._clock.now(deadline_s=1.0)
        self._check_rate_limit(source, now)
        candidate = self._digest(token)
        matched: tuple[str, str] | None = None
        for stored_digest, target in self._index.items():
            if hmac.compare_digest(stored_digest, candidate):
                matched = target
        if matched is None:
            self._record_failure(source, now)
            raise UnauthorizedError("unauthorized")
        home_id, patch_id = matched
        try:
            raw = self._records.get_kv(home_id, "patches", patch_id)
        except PortError:
            raise FrontDoorUnavailableError("harness needs attention") from None
        if raw is None:
            self._record_failure(source, now)
            raise UnauthorizedError("unauthorized")
        data = json.loads(raw)
        self._failures.pop(source, None)
        return VerifiedCaller(
            home_id=home_id,
            patch_id=patch_id,
            label=str(data["label"]),
            parts=tuple(str(p) for p in data["parts"]),
        )

    def update_parts(self, caller: VerifiedCaller, parts: list[str]) -> VerifiedCaller:
        raw = self._records.get_kv(caller.home_id, "patches", caller.patch_id)
        data = json.loads(raw or "{}")
        data["parts"] = list(parts)
        self._records.put_kv(caller.home_id, "patches", caller.patch_id, json.dumps(data))
        return VerifiedCaller(
            home_id=caller.home_id,
            patch_id=caller.patch_id,
            label=caller.label,
            parts=tuple(parts),
        )

    def remove(self, home_id: str, patch_id: str) -> bool:
        return self._records.delete_kv(home_id, "patches", patch_id)
