"""Authenticated phone Memory API: facts, suggestions, retention, and R9 exports (008 T05)."""

import json
import secrets
from collections.abc import Callable, Mapping
from contextlib import suppress
from dataclasses import asdict, dataclass
from typing import Literal, cast

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_fact_1 import Fact
from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.gate.memory_export import can_manage_export
from harness.ports.clock import ClockPort
from harness.ports.errors import PortError
from harness.records.export_grants import ExportGrantStore, StoredExportGrant
from harness.records.memory import MAX_FACT_CHARS, MemoryLimitError, MemoryStore, RetentionMode
from harness.records.service import RecordsService
from harness.runner.job_record import JobStore, digest_of

HTTP_OK, HTTP_BAD_REQUEST, HTTP_FORBIDDEN, HTTP_NOT_FOUND, HTTP_CONFLICT = 200, 400, 403, 404, 409
_SUGGEST_NS = "memory_suggestions"
_INDEX_KEY = "_index"
_RETENTION_MODES: tuple[RetentionMode, ...] = ("off", "10m", "1d")
_DATA_CLASSES = ("recent_talk", "facts")
_SCOPES = ("personal", "shared")


@dataclass(frozen=True)
class MemoryDeps:
    """Dependencies wired into MemoryService."""

    front_door: FrontDoor
    memory: MemoryStore
    export_grants: ExportGrantStore
    records: RecordsService
    clock: ClockPort
    provider_receiver: str = ""


@dataclass(frozen=True)
class _Suggestion:
    suggestion_id: str
    owner_scope: Literal["personal", "shared"]
    owners: tuple[str, ...]
    text: str
    source_patch_id: str
    from_outside: bool
    created_at: int


@dataclass(frozen=True)
class _Actor:
    home_id: str
    actor: str
    is_admin: bool


def _caller_identity(caller: VerifiedCaller) -> _Actor | None:
    is_admin = caller.role == "admin" or caller.approver
    is_phone = caller.role in ("admin", "member") or caller.approver
    actor = caller.person or ("admin" if is_admin else "")
    if not is_phone or not actor:
        return None
    return _Actor(caller.home_id, actor, is_admin)


def _encode_suggestion(s: _Suggestion) -> str:
    return json.dumps({**asdict(s), "owners": list(s.owners)}, ensure_ascii=False)


def _decode_suggestion(raw: str) -> _Suggestion:
    d = cast("dict[str, object]", json.loads(raw))
    scope = cast("Literal['personal', 'shared']", d["owner_scope"])
    owners = tuple(str(o) for o in cast("list[object]", d["owners"]))
    return _Suggestion(
        suggestion_id=str(d["suggestion_id"]),
        owner_scope=scope,
        owners=owners,
        text=str(d["text"]),
        source_patch_id=str(d["source_patch_id"]),
        from_outside=bool(d["from_outside"]),
        created_at=int(cast("int", d["created_at"])),
    )


def _can_decide(s: _Suggestion, *, actor: str, is_admin: bool) -> bool:
    if s.owner_scope == "personal":
        return actor in s.owners
    return is_admin or actor in s.owners


class MemoryService:
    """Authenticated phone Memory operations per home (008 R1..R9, zero log leaks)."""

    def __init__(self, deps: MemoryDeps) -> None:
        self._door = deps.front_door
        self._memory = deps.memory
        self._grants = deps.export_grants
        self._records = deps.records
        self._clock = deps.clock
        self._receiver = deps.provider_receiver

    def _ids(self, home_id: str) -> list[str]:
        raw = self._records.get_kv(home_id, _SUGGEST_NS, _INDEX_KEY)
        return cast("list[str]", json.loads(raw)) if raw else []

    def _suggestions(self, home_id: str) -> list[_Suggestion]:
        raws = (self._records.get_kv(home_id, _SUGGEST_NS, sid) for sid in self._ids(home_id))
        return [_decode_suggestion(raw) for raw in raws if raw is not None]

    def startup(self, homes: tuple[str, ...], *, system_home: str) -> None:
        """Purge expired 1d talk and record active provider for all configured homes on boot."""
        for home_id in homes:
            if home_id != system_home:
                self._memory.purge_expired(home_id)
                if self._receiver:
                    self._grants.record_provider(home_id, self._receiver)

    def purge_all(self, homes: tuple[str, ...], *, system_home: str = "_system") -> int:
        """Purge expired 1d talk across all configured homes (used by background timer)."""
        removed = 0
        for home_id in homes:
            if home_id != system_home:
                with suppress(PortError):
                    removed += self._memory.purge_expired(home_id)
        return removed

    def capture_engine_suggestion(
        self, caller: VerifiedCaller, request_id: str, answer: Answer
    ) -> Answer:
        """Queue any REMEMBER: fact proposed by the model using verified job scope and origin."""
        lines = answer.spoken.splitlines()
        marker = next((line for line in lines if line.strip().startswith("REMEMBER:")), None)
        if marker is None:
            return answer
        fact_text = marker.strip().removeprefix("REMEMBER:").strip()
        if not fact_text or len(fact_text) > MAX_FACT_CHARS:
            return answer
        owners = self._door.ownership(caller.home_id, caller.patch_id)
        scope: Literal["personal", "shared"] = (
            "personal" if owners.personal and len(owners.people) == 1 else "shared"
        )
        owner_list = list(owners.people) if owners.people else ["admin"]
        job_id = f"job-{digest_of(f'{caller.patch_id}\0{request_id}')[:32]}"
        job = JobStore(self._records).load(caller.home_id, job_id)
        from_outside = bool(job is not None and job.after_outside_text)
        self._suggest(
            caller.home_id,
            {
                "text": fact_text,
                "owner_scope": scope,
                "owners": owner_list,
                "source_patch_id": caller.patch_id,
                "from_outside": from_outside,
            },
        )
        kept = "\n".join(line for line in lines if line is not marker).strip()
        reply = kept or "I asked on the phone whether to remember that."
        return answer.model_copy(update={"spoken": reply, "shown": reply})

    def forget_home(self, home_id: str) -> None:
        """Clear all pending fact suggestions for ``home_id``."""
        for sid in self._ids(home_id):
            self._records.delete_kv(home_id, _SUGGEST_NS, sid)
        self._records.delete_kv(home_id, _SUGGEST_NS, _INDEX_KEY)

    def _state(self, home_id: str, *, actor: str, is_admin: bool) -> dict[str, object]:
        facts = [f.model_dump() for f in self._memory.facts_for_person(home_id, actor)]
        pending = [
            {**asdict(s), "owners": list(s.owners)}
            for s in self._suggestions(home_id)
            if _can_decide(s, actor=actor, is_admin=is_admin)
        ]
        retention = {
            str(p["patch_id"]): self._memory.retention(home_id, str(p["patch_id"]))
            for p in self._door.list_patches(home_id)
        }
        grants = [
            asdict(g)
            for g in self._grants.list_grants(home_id)
            if not g.stopped
            and can_manage_export(
                actor=actor, is_admin=is_admin, owner_scope=g.owner_scope, owner=g.owner
            )
        ]
        return {
            "facts": facts,
            "pending_facts": pending,
            "retention": retention,
            "export_grants": grants,
            "provider_receiver": self._receiver,
            "is_admin": is_admin,
            "actor": actor,
        }

    def _delete_fact(
        self, home_id: str, actor: str, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        fact_id = body.get("fact_id")
        if not isinstance(fact_id, str) or not fact_id.strip():
            return HTTP_BAD_REQUEST, {"error": "invalid_fact_id"}
        if not self._memory.delete_fact(home_id, fact_id, actor=actor):
            return HTTP_NOT_FOUND, {"error": "not_found"}
        return HTTP_OK, {"deleted": fact_id}

    def _suggest(self, home_id: str, body: Mapping[str, object]) -> tuple[int, dict[str, object]]:
        text = body.get("text")
        scope = body.get("owner_scope")
        raw_owners = body.get("owners")
        patch_id = body.get("source_patch_id")
        from_outside = body.get("from_outside", False)
        owners_list = cast("list[object]", raw_owners) if isinstance(raw_owners, list) else []
        if (
            not isinstance(text, str)
            or not text.strip()
            or len(text) > MAX_FACT_CHARS
            or scope not in _SCOPES
            or not owners_list
            or not all(isinstance(o, str) and o.strip() for o in owners_list)
            or (scope == "personal" and len(owners_list) != 1)
            or not isinstance(patch_id, str)
            or not patch_id.strip()
            or not isinstance(from_outside, bool)
        ):
            return HTTP_BAD_REQUEST, {"error": "invalid_suggestion"}
        sid = f"sug-{secrets.token_hex(8)}"
        sug = _Suggestion(
            sid,
            scope,
            tuple(str(o) for o in owners_list),
            text,
            patch_id,
            from_outside,
            int(self._clock.now(deadline_s=1.0)),
        )
        self._records.put_kv(home_id, _SUGGEST_NS, sid, _encode_suggestion(sug))
        self._records.put_kv(
            home_id, _SUGGEST_NS, _INDEX_KEY, json.dumps([*self._ids(home_id), sid])
        )
        return HTTP_OK, {"suggestion": {**asdict(sug), "owners": list(sug.owners)}}

    def _decide(self, who: _Actor, body: Mapping[str, object]) -> tuple[int, dict[str, object]]:
        sid = body.get("suggestion_id")
        yes = body.get("yes")
        if not isinstance(sid, str) or not isinstance(yes, bool):
            return HTTP_BAD_REQUEST, {"error": "invalid_decision"}
        raw = self._records.get_kv(who.home_id, _SUGGEST_NS, sid)
        if raw is None:
            return HTTP_NOT_FOUND, {"error": "not_found"}
        sug = _decode_suggestion(raw)
        if not _can_decide(sug, actor=who.actor, is_admin=who.is_admin):
            return HTTP_FORBIDDEN, {"error": "forbidden"}
        self._records.delete_kv(who.home_id, _SUGGEST_NS, sid)
        kept = [i for i in self._ids(who.home_id) if i != sid]
        self._records.put_kv(who.home_id, _SUGGEST_NS, _INDEX_KEY, json.dumps(kept))
        if not yes:
            return HTTP_OK, {"saved": False}
        fact = Fact(
            format="homie.fact/1",
            fact_id=f"fact-{secrets.token_hex(8)}",
            owner_scope=sug.owner_scope,
            owners=list(sug.owners),
            text=sug.text,
            created_at=int(self._clock.now(deadline_s=1.0)),
            source_patch_id=sug.source_patch_id,
            from_outside=sug.from_outside,
        )
        try:
            self._memory.save_fact(who.home_id, fact)
        except MemoryLimitError:
            return HTTP_CONFLICT, {"error": "fact_limit_reached"}
        return HTTP_OK, {"saved": True, "fact": fact.model_dump()}

    def _retention(self, who: _Actor, body: Mapping[str, object]) -> tuple[int, dict[str, object]]:
        patch_id = body.get("patch_id")
        mode = body.get("mode")
        if not isinstance(patch_id, str) or mode not in _RETENTION_MODES:
            return HTTP_BAD_REQUEST, {"error": "invalid_retention"}
        if not self._door.has(who.home_id, patch_id):
            return HTTP_NOT_FOUND, {"error": "not_found"}
        owners = self._door.ownership(who.home_id, patch_id)
        allowed = who.is_admin or (owners.personal and who.actor in owners.people)
        if not allowed:
            return HTTP_FORBIDDEN, {"error": "forbidden"}
        self._memory.set_retention(who.home_id, patch_id, mode)
        return HTTP_OK, {"patch_id": patch_id, "mode": mode}

    def _revoke_export(
        self, who: _Actor, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        gid = body.get("grant_id")
        if not isinstance(gid, str) or not gid.strip():
            return HTTP_BAD_REQUEST, {"error": "invalid_grant_id"}
        found = next((g for g in self._grants.list_grants(who.home_id) if g.grant_id == gid), None)
        if found is None:
            return HTTP_NOT_FOUND, {"error": "not_found"}
        if not can_manage_export(
            actor=who.actor, is_admin=who.is_admin, owner_scope=found.owner_scope, owner=found.owner
        ):
            return HTTP_FORBIDDEN, {"error": "forbidden"}
        self._grants.revoke_grant(who.home_id, gid)
        return HTTP_OK, {"revoked": gid}

    def _grant_export(
        self, who: _Actor, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        data_class = body.get("data_class")
        scope = body.get("owner_scope")
        owner = body.get("owner")
        receiver = body.get("provider_receiver")
        ends_at = body.get("ends_at", 0)
        if (
            data_class not in _DATA_CLASSES
            or scope not in _SCOPES
            or not isinstance(owner, str)
            or not owner.strip()
            or not isinstance(receiver, str)
            or not receiver.strip()
            or type(ends_at) is not int
            or ends_at < 0
        ):
            return HTTP_BAD_REQUEST, {"error": "invalid_grant"}
        if not can_manage_export(
            actor=who.actor, is_admin=who.is_admin, owner_scope=scope, owner=owner
        ):
            return HTTP_FORBIDDEN, {"error": "forbidden"}
        grant = StoredExportGrant(
            grant_id=f"eg-{secrets.token_hex(8)}",
            home_id=who.home_id,
            data_class=data_class,
            owner_scope=scope,
            owner=owner,
            provider_receiver=receiver,
            granted_by=who.actor,
            granted_at=int(self._clock.now(deadline_s=1.0)),
            ends_at=ends_at,
        )
        self._grants.save_grant(grant)
        return HTTP_OK, {"grant": asdict(grant)}

    def _export(self, who: _Actor, body: Mapping[str, object]) -> tuple[int, dict[str, object]]:
        op = body.get("action")
        if op == "revoke":
            return self._revoke_export(who, body)
        if op == "grant":
            return self._grant_export(who, body)
        return HTTP_BAD_REQUEST, {"error": "invalid_action"}

    def handle(
        self, caller: object, action: str, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        """Handle one authenticated Memory API action."""
        who = _caller_identity(cast("VerifiedCaller", caller))
        if who is None:
            return HTTP_FORBIDDEN, {"error": "forbidden"}

        routes: dict[str, Callable[[], tuple[int, dict[str, object]]]] = {
            "state": lambda: (
                HTTP_OK,
                self._state(who.home_id, actor=who.actor, is_admin=who.is_admin),
            ),
            "facts_get": lambda: (
                HTTP_OK,
                {
                    "facts": [
                        f.model_dump()
                        for f in self._memory.facts_for_person(who.home_id, who.actor)
                    ]
                },
            ),
            "fact_delete": lambda: self._delete_fact(who.home_id, who.actor, body),
            "suggest": lambda: self._suggest(who.home_id, body),
            "decide": lambda: self._decide(who, body),
            "retention": lambda: self._retention(who, body),
            "export": lambda: self._export(who, body),
        }
        fn = routes.get(action)
        return fn() if fn is not None else (HTTP_NOT_FOUND, {"error": "not_found"})


def wire_memory(
    front_door: FrontDoor,
    records: RecordsService,
    clock: ClockPort,
    homes: tuple[str, ...],
    *,
    provider_receiver: str,
) -> tuple[MemoryStore, ExportGrantStore, MemoryService]:
    """Create MemoryStore, ExportGrantStore, MemoryService and register erase + boot hooks."""
    memory = MemoryStore(records, clock)
    grants = ExportGrantStore(records)
    api = MemoryService(MemoryDeps(front_door, memory, grants, records, clock, provider_receiver))
    front_door.on_erase.extend((memory.forget_home, grants.forget_home, api.forget_home))
    with suppress(PortError):
        api.startup(homes, system_home="_system")
    return memory, grants, api
