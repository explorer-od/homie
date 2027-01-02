"""Front door: pairing, key verification, revocation, and rate limiting (DOR-1..5)."""

import hashlib
import hmac
import json
import secrets
import threading
from collections.abc import Callable, Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field, replace
from typing import NoReturn, cast

from contracts.generated.homie_pair_1 import Pair
from harness.front_door.keys import KEY_LIST, SYSTEM_HOME, HomeKeys, Keys, unique_suffix
from harness.front_door.owners import ADMIN, NOBODY, OwnerError, Owners, Ownership, check_member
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


class NameTakenError(FrontDoorError):
    """Raised when a patch name is already used by another live patch in the same home (019 R2)."""


def _norm_name(label: str) -> str:
    return label.strip().casefold()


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


PATCHES = "patches"
_TRIES = 20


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
        self._keys = HomeKeys(records)
        self._clock = clock
        self._code_ttl_s = code_ttl_s
        self._max_failures = max_failures
        self._lockout_s = lockout_s
        self._codes: dict[str, _CodeEntry] = {}
        self._failures: dict[str, tuple[int, float]] = {}
        self._codes_lock = threading.Lock()
        self._pair_lock = threading.Lock()
        self.on_erase: list[Callable[[str], None]] = []
        self.on_remove: list[Callable[[str, str], None]] = []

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
                self._keys.forget_all(home_id)
                self._records.delete_kv(SYSTEM_HOME, KEY_LIST, candidate)
                return None
            data = self._saved(home_id, patch_id)
        except PortError:
            raise FrontDoorUnavailableError("harness needs attention") from None
        if data is None or not hmac.compare_digest(str(idx["digest"]), candidate):
            return None
        role, person = self._whose(data)
        return VerifiedCaller(
            home_id=home_id,
            patch_id=patch_id,
            label=str(data["label"]),
            parts=tuple(cast("list[str]", data["parts"])),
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

    def _saved(self, home_id: str, patch_id: str) -> dict[str, object] | None:
        """What is saved of a patch or phone, or None once its removal has begun."""
        raw = self._records.get_kv(home_id, PATCHES, patch_id)
        data: dict[str, object] = {"removed": True} if raw is None else json.loads(raw)
        return None if data.get("removed") else data

    def _save_patch(self, patch_id: str, entry: _CodeEntry, payload: str, index_val: str) -> None:
        home_id = entry.home_id
        digest = str(json.loads(index_val)["digest"])

        def of_same_person(keys: Keys) -> Mapping[str, str]:
            return self._members(home_id, keys).get(entry.person, {})

        self._records.put_kv(home_id, PATCHES, patch_id, payload)
        was_empty = not self._keys.read(home_id)
        try:
            self._keys.begin(home_id, digest)
            self._records.put_kv(SYSTEM_HOME, KEY_LIST, digest, index_val)
            self._keys.finish(home_id, digest, of_same_person)
        except PortError:
            # Saved together or not at all: undo what was written.
            with suppress(PortError):
                self._records.delete_kv(home_id, PATCHES, patch_id)
                self._records.delete_kv(SYSTEM_HOME, KEY_LIST, digest)
                self._keys.undo(home_id, digest, was_empty=was_empty)
            raise

    def _live_patch_labels(self, home_id: str) -> list[tuple[str, str]]:
        found: list[tuple[str, str]] = []
        for digest in self._keys.read(home_id):
            index = self._records.get_kv(SYSTEM_HOME, KEY_LIST, digest)
            if index is None:
                continue
            patch_id = str(json.loads(index)["patch_id"])
            saved = self._saved(home_id, patch_id)
            if saved is not None and self._whose(saved)[0] == "patch":
                found.append((patch_id, str(saved["label"])))
        return found

    def patch_display_name(self, home_id: str, patch_id: str) -> str:
        """Server-owned display name for ``patch_id``; disambiguates clashes (019 R1)."""
        saved = self._saved(home_id, patch_id)
        if saved is None:
            return ""
        label = str(saved["label"]).strip()
        norm = _norm_name(label)
        peers = [pid for pid, lbl in self._live_patch_labels(home_id) if _norm_name(lbl) == norm]
        if len(peers) > 1:
            suffix = unique_suffix(patch_id, peers)
            return f"{label[: max(1, 60 - len(suffix))]} (#{suffix})"
        return label[:64]

    def pair(self, msg: Pair, *, source: str = "default") -> PairingResult:
        """Trade a valid pairing code for a new patch and its token, or refuse the source."""
        now = self._clock.now(deadline_s=1.0)
        # A short code can be guessed, so a slowed source is refused before the code is read.
        self._refuse_if_limited(source, now)
        with self._pair_lock:
            entry = self._take_code(msg.code, now)
            if entry is None:
                self._fail_source(source, now)
            try:
                if entry.role == "patch":
                    norm = _norm_name(msg.label)
                    existing = self._live_patch_labels(entry.home_id)
                    if any(_norm_name(lbl) == norm for _, lbl in existing):
                        self._put_code_back(msg.code, entry)
                        raise NameTakenError("that name is taken")
                patch_id, token = f"patch-{secrets.token_hex(6)}", secrets.token_urlsafe(24)
                digest = self._digest(token)
                is_admin = entry.role == "admin"
                saved = {"label": msg.label, "parts": list(msg.parts), "digest": digest}
                whose = {"approver": is_admin, "role": entry.role, "person": entry.person}
                payload = json.dumps(saved | whose)
                idx = json.dumps({"home_id": entry.home_id, "patch_id": patch_id, "digest": digest})
                self._save_patch(patch_id, entry, payload, idx)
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
        for _ in range(_TRIES):
            raw = self._records.get_kv(caller.home_id, PATCHES, caller.patch_id)
            if raw is None or (data := json.loads(raw)).get("removed"):
                raise UnauthorizedError("unauthorized")
            value = json.dumps({**data, "parts": list(parts)})
            # Written only over what was read, so a removal meanwhile stands.
            if self._records.put_kv_if(caller.home_id, PATCHES, caller.patch_id, raw, value):
                return replace(caller, parts=tuple(parts))
        raise FrontDoorUnavailableError("harness needs attention")

    def remove(self, home_id: str, patch_id: str) -> bool:
        """Forget the patch and its key, reporting whether the patch was there."""
        raw = self._records.get_kv(home_id, PATCHES, patch_id)
        if raw is None:
            return False
        data = json.loads(raw)
        digest = str(data["digest"])
        # This one write removes it: the key is refused and a last phone's person owns nothing.
        # If a later step fails, removing it again finishes the work.
        self._records.put_kv(home_id, PATCHES, patch_id, json.dumps({**data, "removed": True}))
        self._records.delete_kv(SYSTEM_HOME, KEY_LIST, digest)
        self._keys.drop(home_id, digest)
        self._owners.forget(home_id, patch_id)
        deleted = self._records.delete_kv(home_id, PATCHES, patch_id)
        for notify in self.on_remove:
            notify(home_id, patch_id)
        return deleted

    def has(self, home_id: str, patch_id: str) -> bool:
        """Whether that patch is still paired with the home."""
        return self._saved(home_id, patch_id) is not None

    def membership_of(self, home_id: str, patch_id: str) -> str:
        """Return the stable verified membership id for a live phone, or empty."""
        saved = self._saved(home_id, patch_id)
        if saved is None:
            return ""
        return self._keys.read(home_id).get(str(saved["digest"])) or ""

    def people(self, home_id: str) -> tuple[str, ...]:
        """Everybody with a phone that finished pairing and is still paired.

        Read from the keys themselves, so it can't disagree with who can sign in.
        """
        return tuple(sorted(self._members(home_id, self._keys.read(home_id))))

    def _members(self, home_id: str, keys: Keys) -> dict[str, dict[str, str]]:
        """Each person whose phone can sign in, with their phones' keys and memberships."""
        found: dict[str, dict[str, str]] = {}
        for digest, membership in keys.items():
            index = self._records.get_kv(SYSTEM_HOME, KEY_LIST, digest)
            if index is None or membership is None:
                continue
            saved = self._saved(home_id, str(json.loads(index)["patch_id"]))
            person = "" if saved is None else self._whose(saved)[1]
            if person:
                found.setdefault(person, {})[digest] = membership
        return found

    def _memberships(self, home_id: str) -> dict[str, set[str]]:
        members = self._members(home_id, self._keys.read(home_id))
        return {person: set(phones.values()) for person, phones in members.items()}

    @staticmethod
    def _whose(saved: dict[str, object]) -> tuple[str, str]:
        """The role and person of a saved key."""
        # A key saved before there were members says only whether it may approve.
        role = str(saved.get("role") or ("admin" if saved.get("approver") is True else "patch"))
        return role, str(saved.get("person") or (ADMIN if role == "admin" else ""))

    def ownership(self, home_id: str, patch_id: str) -> Ownership:
        """Whose a patch is."""
        if not self.has(home_id, patch_id):
            return NOBODY
        return self._owners.ownership(home_id, patch_id, self._memberships(home_id))

    def list_patches(self, home_id: str) -> list[dict[str, object]]:
        """Return every live paired room patch in the home with its current ownership."""
        known = self._memberships(home_id)
        found: list[dict[str, object]] = []
        for digest in self._keys.read(home_id):
            index = self._records.get_kv(SYSTEM_HOME, KEY_LIST, digest)
            if index is None:
                continue
            patch_id = str(json.loads(index)["patch_id"])
            saved = self._saved(home_id, patch_id)
            if saved is None or self._whose(saved)[0] != "patch":
                continue
            own = self._owners.ownership(home_id, patch_id, known)
            found.append(
                {
                    "patch_id": patch_id,
                    "label": str(saved["label"]),
                    "parts": list(cast("list[str]", saved["parts"])),
                    "personal": own.personal,
                    "people": list(own.people),
                }
            )
        return sorted(found, key=lambda row: (str(row["label"]), str(row["patch_id"])))

    def set_ownership(
        self, home_id: str, patch_id: str, people: Sequence[str], *, personal: bool
    ) -> None:
        """Give a patch to one person, or let named people share it. Only the admin's command."""
        saved = self._saved(home_id, patch_id)
        if saved is None or self._whose(saved)[0] != "patch":
            raise OwnerError("there is no patch of this home with that id")
        wanted = Ownership(personal, tuple(people))
        self._owners.give(home_id, patch_id, wanted, self._memberships(home_id))

    def erase_home(self, home_id: str) -> None:
        """Forget every key of the home, then erase the home's records (REC-4)."""
        with self._codes_lock:
            self._codes = {c: e for c, e in self._codes.items() if e.home_id != home_id}
        self._keys.forget_all(home_id)
        for forget in self.on_erase:
            forget(home_id)
        self._records.erase_home(home_id)
