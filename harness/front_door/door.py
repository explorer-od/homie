"""Front door: pairing, key verification, revocation, and rate limiting (DOR-1..5)."""

import hashlib
import hmac
import json
import secrets
import threading
from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from typing import NoReturn

from contracts.generated.homie_pair_1 import Pair
from harness.front_door.owners import ADMIN, OwnerError, Owners, Ownership, check_member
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
    approver: bool = False
    role: str = "patch"
    """Whose key this is: a patch's, a member's phone or the admin's phone."""
    person: str = ""


@dataclass(frozen=True)
class PairingResult:
    """Credentials returned once when a patch pairs."""

    patch_id: str
    token: str = field(repr=False)
    home_id: str


@dataclass(frozen=True)
class _CodeEntry:
    home_id: str
    expires_at: float
    role: str = "patch"
    person: str = ""


SYSTEM_HOME = "_system"
KEY_LIST = "token_index"
HOME_KEYS = "home_keys"
PATCHES = "patches"


class FrontDoor:
    """Owns pairing codes, patch keys, revocation, and per-source rate limits."""

    max_tracked_sources: int = 1024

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
        self._owners = Owners(records)
        self._clock = clock
        self._code_ttl_s = code_ttl_s
        self._max_failures = max_failures
        self._lockout_s = lockout_s
        self._codes: dict[str, _CodeEntry] = {}
        self._failures: dict[str, tuple[int, float]] = {}
        self._codes_lock = threading.Lock()
        self._keys_lock = threading.Lock()
        # What else holds a home's words in memory is told when the home is erased.
        self.on_erase: list[Callable[[str], None]] = []

    @staticmethod
    def _digest(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def tracked_sources(self) -> tuple[str, ...]:
        """Name every source that currently has failed attempts on record."""
        return tuple(self._failures)

    def issue_code(self, home_id: str, *, approver: bool = False, member: str = "") -> str:
        """Hand out a fresh pairing code for the home that expires after the code lifetime.

        The code says what it makes: a patch, a named member's phone, or the admin's phone.
        """
        check_member(member)
        if approver and member:
            raise OwnerError("one code makes one thing")
        role = "admin" if approver else "member" if member else "patch"
        now = self._clock.now(deadline_s=1.0)
        code = f"PAIR-{secrets.token_hex(4).upper()}"
        self._codes[code] = _CodeEntry(
            home_id, now + self._code_ttl_s, role, ADMIN if approver else member
        )
        return code

    def _refuse_if_limited(self, source: str, now: float) -> None:
        _count, until = self._failures.get(source, (0, 0.0))
        if until > now:
            raise RateLimitedError("too many failed attempts")

    def _fail_source(self, source: str, now: float) -> NoReturn:
        self._refuse_if_limited(source, now)
        for key in [k for k, (_c, u) in self._failures.items() if u and now >= u]:
            self._failures.pop(key, None)
        if source not in self._failures and len(self._failures) >= self.max_tracked_sources:
            self._failures.pop(next(iter(self._failures)), None)
        count, _ = self._failures.get(source, (0, 0.0))
        count += 1
        new_until = now + self._lockout_s if count >= self._max_failures else 0.0
        self._failures[source] = (count, new_until)
        raise UnauthorizedError("unauthorized")

    def _lookup(self, candidate: str) -> VerifiedCaller | None:
        try:
            idx_raw = self._records.get_kv(SYSTEM_HOME, KEY_LIST, candidate)
            if idx_raw is None:
                return None
            idx = json.loads(idx_raw)
            home_id, patch_id = str(idx["home_id"]), str(idx["patch_id"])
            if self._records.is_erased(home_id):
                # A line left by an erase that bypassed the front door: answer as unknown.
                self._forget_keys(home_id)
                self._records.delete_kv(SYSTEM_HOME, KEY_LIST, candidate)
                return None
            raw = self._records.get_kv(home_id, PATCHES, patch_id)
        except PortError:
            raise FrontDoorUnavailableError("harness needs attention") from None
        if raw is None or not hmac.compare_digest(str(idx["digest"]), candidate):
            return None
        data = json.loads(raw)
        role, person = self._whose(data)
        return VerifiedCaller(
            home_id=home_id,
            patch_id=patch_id,
            label=str(data["label"]),
            parts=tuple(str(p) for p in data["parts"]),
            approver=role == "admin",
            role=role,
            person=person,
        )

    def _take_code(self, code: str, now: float) -> _CodeEntry | None:
        with self._codes_lock:
            entry = self._codes.pop(code, None)
        if entry is None or now >= entry.expires_at:
            return None
        return entry

    def _put_code_back(self, code: str, entry: _CodeEntry) -> None:
        with self._codes_lock:
            self._codes[code] = entry

    def _home_keys(self, home_id: str) -> list[str]:
        raw = self._records.get_kv(SYSTEM_HOME, HOME_KEYS, home_id)
        return [] if raw is None else [str(d) for d in json.loads(raw)]

    def _set_home_keys(self, home_id: str, digests: list[str]) -> None:
        if digests:
            self._records.put_kv(SYSTEM_HOME, HOME_KEYS, home_id, json.dumps(digests))
        else:
            self._records.delete_kv(SYSTEM_HOME, HOME_KEYS, home_id)

    def _drop_home_key(self, home_id: str, digest: str) -> None:
        with self._keys_lock:
            self._set_home_keys(home_id, [d for d in self._home_keys(home_id) if d != digest])

    def _forget_keys(self, home_id: str) -> None:
        with self._keys_lock:
            for digest in self._home_keys(home_id):
                self._records.delete_kv(SYSTEM_HOME, KEY_LIST, digest)
            self._records.delete_kv(SYSTEM_HOME, HOME_KEYS, home_id)

    def _save_patch(self, patch_id: str, entry: _CodeEntry, payload: str, index_val: str) -> None:
        home_id = entry.home_id
        digest = str(json.loads(index_val)["digest"])
        # A name can only be left over from before: a new phone must not inherit it.
        if entry.person:
            self._release_if_no_phone(home_id, entry.person)
        self._records.put_kv(home_id, PATCHES, patch_id, payload)
        try:
            with self._keys_lock:
                self._set_home_keys(home_id, [*self._home_keys(home_id), digest])
            self._records.put_kv(SYSTEM_HOME, KEY_LIST, digest, index_val)
        except PortError:
            # Saved together or not at all: undo what was written.
            with suppress(PortError):
                self._records.delete_kv(home_id, PATCHES, patch_id)
                self._drop_home_key(home_id, digest)
            raise

    def pair(self, msg: Pair, *, source: str = "default") -> PairingResult:
        """Trade a valid pairing code for a new patch and its token, or refuse the source."""
        now = self._clock.now(deadline_s=1.0)
        # A short code can be guessed, so a slowed source is refused before the code is read.
        self._refuse_if_limited(source, now)
        entry = self._take_code(msg.code, now)
        if entry is None:
            self._fail_source(source, now)
        patch_id = f"patch-{secrets.token_hex(6)}"
        token = secrets.token_urlsafe(24)
        digest = self._digest(token)
        saved = {"label": msg.label, "parts": list(msg.parts), "digest": digest}
        whose = {"approver": entry.role == "admin", "role": entry.role, "person": entry.person}
        payload = json.dumps(saved | whose)
        index_val = json.dumps({"home_id": entry.home_id, "patch_id": patch_id, "digest": digest})
        try:
            self._save_patch(patch_id, entry, payload, index_val)
        except PortError:
            self._put_code_back(msg.code, entry)
            raise FrontDoorUnavailableError("harness needs attention") from None
        self._failures.pop(source, None)
        return PairingResult(patch_id=patch_id, token=token, home_id=entry.home_id)

    def verify(self, token: str, *, source: str = "default") -> VerifiedCaller:
        """Return the patch a token belongs to, or count a failure against the source."""
        now = self._clock.now(deadline_s=1.0)
        caller = self._lookup(self._digest(token))
        if caller is None:
            self._fail_source(source, now)
        self._failures.pop(source, None)
        return caller

    def update_parts(self, caller: VerifiedCaller, parts: list[str]) -> VerifiedCaller:
        """Save the patch's new list of parts and return the caller with those parts."""
        raw = self._records.get_kv(caller.home_id, PATCHES, caller.patch_id)
        if raw is None:
            raise UnauthorizedError("unauthorized")
        data = json.loads(raw)
        data["parts"] = list(parts)
        self._records.put_kv(caller.home_id, PATCHES, caller.patch_id, json.dumps(data))
        return VerifiedCaller(
            home_id=caller.home_id,
            patch_id=caller.patch_id,
            label=caller.label,
            parts=tuple(parts),
            approver=caller.approver,
            role=caller.role,
            person=caller.person,
        )

    def remove(self, home_id: str, patch_id: str) -> bool:
        """Forget the patch and its key, reporting whether the patch was there."""
        raw = self._records.get_kv(home_id, PATCHES, patch_id)
        if raw is None:
            return False
        digest = str(json.loads(raw)["digest"])
        person = self._whose(json.loads(raw))[1]
        # Before the key goes: if this can't be saved, the phone stays and can be removed again.
        if person:
            self._release_if_no_phone(home_id, person, leaving=patch_id)
        self._records.delete_kv(SYSTEM_HOME, KEY_LIST, digest)
        self._drop_home_key(home_id, digest)
        self._owners.forget(home_id, patch_id)
        return self._records.delete_kv(home_id, PATCHES, patch_id)

    def has(self, home_id: str, patch_id: str) -> bool:
        """Whether that patch is still paired with the home."""
        return self._records.get_kv(home_id, PATCHES, patch_id) is not None

    def people(self, home_id: str) -> tuple[str, ...]:
        """Everybody with a phone that finished pairing and is still paired.

        Read from the keys themselves, so it can't disagree with who can sign in.
        """
        return tuple(sorted({person for _, person in self._paired(home_id)} - {""}))

    def _paired(self, home_id: str) -> list[tuple[str, str]]:
        """Each patch or phone that can sign in, with whose it is ("" for a patch)."""
        found: list[tuple[str, str]] = []
        for digest in self._home_keys(home_id):
            index = self._records.get_kv(SYSTEM_HOME, KEY_LIST, digest)
            if index is None:
                continue
            patch_id = str(json.loads(index)["patch_id"])
            raw = self._records.get_kv(home_id, PATCHES, patch_id)
            if raw is not None:
                found.append((patch_id, self._whose(json.loads(raw))[1]))
        return found

    def _release_if_no_phone(self, home_id: str, person: str, *, leaving: str = "") -> None:
        """Take a person off every patch, unless a phone of theirs other than `leaving` remains.

        Their own patches then belong to nobody until the admin assigns them again (R3).
        """
        paired = self._paired(home_id)
        if not any(whose == person and patch_id != leaving for patch_id, whose in paired):
            self._owners.release(home_id, person, [patch_id for patch_id, _ in paired])

    @staticmethod
    def _whose(saved: dict[str, object]) -> tuple[str, str]:
        """The role and person of a saved key."""
        # A key saved before there were members says only whether it may approve.
        role = str(saved.get("role") or ("admin" if saved.get("approver") is True else "patch"))
        return role, str(saved.get("person") or (ADMIN if role == "admin" else ""))

    def ownership(self, home_id: str, patch_id: str) -> Ownership:
        """Whose a patch is."""
        return self._owners.ownership(home_id, patch_id)

    def set_ownership(
        self, home_id: str, patch_id: str, people: Sequence[str], *, personal: bool
    ) -> None:
        """Give a patch to one person, or let named people share it. Only the admin's command."""
        raw = self._records.get_kv(home_id, PATCHES, patch_id)
        if (
            raw is None
            or json.loads(raw).get("role", "patch") != "patch"
            or json.loads(raw)["approver"]
        ):
            raise OwnerError("there is no patch of this home with that id")
        wanted = Ownership(personal, tuple(people))
        self._owners.give(home_id, patch_id, wanted, self.people(home_id))

    def erase_home(self, home_id: str) -> None:
        """Forget every key of the home, then erase the home's records (REC-4)."""
        with self._codes_lock:
            self._codes = {c: e for c, e in self._codes.items() if e.home_id != home_id}
        self._forget_keys(home_id)
        for forget in self.on_erase:
            forget(home_id)
        self._records.erase_home(home_id)
