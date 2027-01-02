"""Recent talk (off/10m/1d) and lasting facts store per home and patch (Spec 008 T02)."""

import json
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, cast

from contracts.generated.homie_fact_1 import Fact
from harness.ports.clock import ClockPort
from harness.records.service import RecordsService

RetentionMode = Literal["off", "10m", "1d"]
_RETENTION_MODES = ("off", "10m", "1d")
_TEN_MIN_S = 600
_ONE_DAY_S = 86_400
MAX_FACTS_PER_HOME = 200
MAX_FACT_CHARS = 200
_RETENTION_NS = "memory_retention"
_TALK_NS = "recent_talk"
_FACTS_NS = "facts"
_INDEX_KEY = "_index"


class MemoryLimitError(Exception):
    """Raised when saving a fact would exceed the home's 200-fact cap."""


@dataclass(frozen=True)
class TalkTurn:
    """One spoken or answered turn kept in recent talk."""

    role: str
    text: str
    timestamp: int


def _talk_key(patch_id: str, scope: str) -> str:
    return f"{patch_id}|{scope}"


def _encode_turns(turns: list[TalkTurn]) -> str:
    return json.dumps([{"role": t.role, "text": t.text, "timestamp": t.timestamp} for t in turns])


def _decode_turns(raw: str | None) -> list[TalkTurn]:
    if not raw:
        return []
    rows = cast("list[dict[str, object]]", json.loads(raw))
    return [
        TalkTurn(str(row["role"]), str(row["text"]), int(cast("int", row["timestamp"])))
        for row in rows
    ]


class MemoryStore:
    """Keeps per-patch recent talk (off/10m in-memory/1d encrypted) and encrypted facts."""

    def __init__(self, records: RecordsService, clock: ClockPort) -> None:
        self._records = records
        self._clock = clock
        self._lock = threading.RLock()
        self._mem_talk: dict[tuple[str, str, str], list[TalkTurn]] = {}

    def _now(self) -> int:
        return int(self._clock.now(deadline_s=1.0))

    def _index_list(self, home_id: str, namespace: str) -> list[str]:
        raw = self._records.get_kv(home_id, namespace, _INDEX_KEY)
        return cast("list[str]", json.loads(raw)) if raw else []

    def _stored_retention(self, home_id: str, patch_id: str) -> RetentionMode:
        raw = self._records.get_kv(home_id, _RETENTION_NS, patch_id)
        if raw in _RETENTION_MODES:
            return raw
        return "10m"

    def retention(self, home_id: str, patch_id: str) -> RetentionMode:
        """Return the configured recent-talk mode for ``patch_id`` (default ``10m``)."""
        return self._stored_retention(home_id, patch_id)

    def set_retention(self, home_id: str, patch_id: str, mode: RetentionMode) -> None:
        """Update recent-talk mode; shortening or disabling purges already-saved talk at once."""
        if mode not in _RETENTION_MODES:
            raise ValueError(f"unsupported retention mode: {mode}")
        with self._lock:
            prev = self._stored_retention(home_id, patch_id)
            if mode == "1d" and prev != "1d":
                # Never resurrect stale on-disk talk left behind by an interrupted downgrade.
                self._purge_disk_talk(home_id, patch_id)
            self._records.put_kv(home_id, _RETENTION_NS, patch_id, mode)
            patches = self._index_list(home_id, _RETENTION_NS)
            if patch_id not in patches:
                patches.append(patch_id)
                self._records.put_kv(home_id, _RETENTION_NS, _INDEX_KEY, json.dumps(patches))
            if mode == "off":
                self._purge_mem_talk(home_id, patch_id)
                self._purge_disk_talk(home_id, patch_id)
            elif mode == "10m":
                if prev == "1d":
                    self._purge_mem_talk(home_id, patch_id)
                self._purge_disk_talk(home_id, patch_id)

    def _purge_mem_talk(self, home_id: str, patch_id: str) -> None:
        with self._lock:
            for key in [k for k in self._mem_talk if k[0] == home_id and k[1] == patch_id]:
                del self._mem_talk[key]

    def _purge_disk_talk(self, home_id: str, patch_id: str) -> None:
        keys = self._index_list(home_id, _TALK_NS)
        prefix = f"{patch_id}|"
        kept: list[str] = []
        for k in keys:
            if k.startswith(prefix):
                self._records.delete_kv(home_id, _TALK_NS, k)
            else:
                kept.append(k)
        if keys:
            self._records.put_kv(home_id, _TALK_NS, _INDEX_KEY, json.dumps(kept))

    def purge_expired(self, home_id: str) -> int:
        """Remove expired 1d encrypted talk for all patches in ``home_id``, even idle ones."""
        with self._lock:
            cutoff = self._now() - _ONE_DAY_S
            keys = self._index_list(home_id, _TALK_NS)
            kept: list[str] = []
            removed = 0
            for key in keys:
                patch_id = key.partition("|")[0]
                raw = self._records.get_kv(home_id, _TALK_NS, key)
                if self._stored_retention(home_id, patch_id) != "1d":
                    self._records.delete_kv(home_id, _TALK_NS, key)
                    removed += 1
                    continue
                turns = _decode_turns(raw)
                live = [t for t in turns if t.timestamp > cutoff]
                if live:
                    if len(live) != len(turns):
                        self._records.put_kv_if(home_id, _TALK_NS, key, raw, _encode_turns(live))
                    kept.append(key)
                else:
                    self._records.delete_kv(home_id, _TALK_NS, key)
                    removed += 1
            if keys and len(kept) != len(keys):
                self._records.put_kv(home_id, _TALK_NS, _INDEX_KEY, json.dumps(kept))
            return removed

    def append_talk(self, home_id: str, patch_id: str, scope: str, turn: TalkTurn) -> None:
        """Record one turn according to the patch's current retention mode."""
        with self._lock:
            mode = self.retention(home_id, patch_id)
            if mode == "off":
                return
            if mode == "10m":
                cutoff = self._now() - _TEN_MIN_S
                cur = [
                    t
                    for t in self._mem_talk.get((home_id, patch_id, scope), [])
                    if t.timestamp > cutoff
                ]
                cur.append(turn)
                self._mem_talk[(home_id, patch_id, scope)] = cur
                return
            if self._stored_retention(home_id, patch_id) != "1d":
                return
            cutoff = self._now() - _ONE_DAY_S
            key = _talk_key(patch_id, scope)
            cur = [
                t
                for t in _decode_turns(self._records.get_kv(home_id, _TALK_NS, key))
                if t.timestamp > cutoff
            ]
            cur.append(turn)
            self._records.put_kv(home_id, _TALK_NS, key, _encode_turns(cur))
            keys = self._index_list(home_id, _TALK_NS)
            if key not in keys:
                keys.append(key)
                self._records.put_kv(home_id, _TALK_NS, _INDEX_KEY, json.dumps(keys))

    def recent_talk(self, home_id: str, patch_id: str, scope: str) -> list[TalkTurn]:
        """Return unexpired recent turns for ``(home_id, patch_id, scope)``."""
        with self._lock:
            mode = self.retention(home_id, patch_id)
            if mode == "off":
                return []
            if mode == "10m":
                cutoff = self._now() - _TEN_MIN_S
                live = [
                    t
                    for t in self._mem_talk.get((home_id, patch_id, scope), [])
                    if t.timestamp > cutoff
                ]
                if live:
                    self._mem_talk[(home_id, patch_id, scope)] = live
                else:
                    self._mem_talk.pop((home_id, patch_id, scope), None)
                return list(live)
            cutoff = self._now() - _ONE_DAY_S
            key = _talk_key(patch_id, scope)
            raw = self._records.get_kv(home_id, _TALK_NS, key)
            if self._stored_retention(home_id, patch_id) != "1d":
                return []
            turns = _decode_turns(raw)
            live = [t for t in turns if t.timestamp > cutoff]
            if len(live) != len(turns):
                if live:
                    self._records.put_kv_if(home_id, _TALK_NS, key, raw, _encode_turns(live))
                else:
                    self._records.delete_kv(home_id, _TALK_NS, key)
            return live

    def save_fact(self, home_id: str, fact: Fact) -> None:
        """Persist one approved fact, enforcing single-owner personal facts and 200-fact cap."""
        if fact.owner_scope == "personal" and len(fact.owners) != 1:
            raise ValueError("personal fact must have exactly one owner")
        ids = self._index_list(home_id, _FACTS_NS)
        if fact.fact_id not in ids and len(ids) >= MAX_FACTS_PER_HOME:
            raise MemoryLimitError(f"home already has {MAX_FACTS_PER_HOME} facts")
        self._records.put_kv(home_id, _FACTS_NS, fact.fact_id, fact.model_dump_json())
        if fact.fact_id not in ids:
            ids.append(fact.fact_id)
            self._records.put_kv(home_id, _FACTS_NS, _INDEX_KEY, json.dumps(ids))

    def _all_facts(self, home_id: str) -> list[Fact]:
        found: list[Fact] = []
        for fid in self._index_list(home_id, _FACTS_NS):
            raw = self._records.get_kv(home_id, _FACTS_NS, fid)
            if raw is not None:
                found.append(Fact.model_validate_json(raw))
        return found

    def facts_for_person(self, home_id: str, person: str) -> list[Fact]:
        """Phone-page view (008 R4/R5): only facts whose owners list includes ``person``."""
        if not person:
            return []
        return [fact for fact in self._all_facts(home_id) if person in fact.owners]

    def facts_for_patch(
        self,
        home_id: str,
        patch_id: str,
        *,
        patch_owners: Sequence[str],
        verified_person: str = "",
    ) -> list[Fact]:
        """Model context view (008 R4/R6): strict patch and speaker isolation."""
        owner_set = set(patch_owners)
        found: list[Fact] = []
        for fact in self._all_facts(home_id):
            if verified_person:
                is_own_personal = fact.owner_scope == "personal" and fact.owners == [
                    verified_person
                ]
                is_own_shared = (
                    fact.owner_scope == "shared"
                    and fact.source_patch_id == patch_id
                    and verified_person in fact.owners
                )
                if is_own_personal or is_own_shared:
                    found.append(fact)
            elif (
                fact.owner_scope == "shared"
                and fact.source_patch_id == patch_id
                and bool(owner_set)
                and owner_set.issubset(set(fact.owners))
            ):
                found.append(fact)
        return found

    def delete_fact(
        self, home_id: str, fact_id: str, *, actor: str, is_admin: bool = False
    ) -> bool:
        """Delete a fact when ``actor`` owns it (or is admin for a shared fact)."""
        raw = self._records.get_kv(home_id, _FACTS_NS, fact_id)
        if raw is None:
            return False
        fact = Fact.model_validate_json(raw)
        allowed = actor in fact.owners or (fact.owner_scope == "shared" and is_admin)
        if not allowed:
            return False
        self._records.delete_kv(home_id, _FACTS_NS, fact_id)
        ids = [fid for fid in self._index_list(home_id, _FACTS_NS) if fid != fact_id]
        self._records.put_kv(home_id, _FACTS_NS, _INDEX_KEY, json.dumps(ids))
        return True

    def forget_home(self, home_id: str) -> None:
        """Clear in-memory talk, encrypted talk, retention settings, and facts (008 R6)."""
        with self._lock:
            for key in [k for k in self._mem_talk if k[0] == home_id]:
                del self._mem_talk[key]
        for ns in (_TALK_NS, _FACTS_NS, _RETENTION_NS):
            for key in self._index_list(home_id, ns):
                self._records.delete_kv(home_id, ns, key)
            self._records.delete_kv(home_id, ns, _INDEX_KEY)
