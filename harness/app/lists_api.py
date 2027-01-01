"""Authenticated phone /lists read and mutate service (018 T03, R3)."""

import secrets
from typing import Any, cast

from harness.front_door.door import VerifiedCaller
from harness.records.service import RecordsService
from harness.registry.registry import Registry
from harness.runner.runner import receipt_for

HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404
HTTP_CONFLICT = 409

MAX_VALUE_LEN = 200
_ALLOWED_KEYS = frozenset(
    {"action", "value", "entry_id", "expected_revision", "confirm", "request_id"}
)


def _is_phone(caller: VerifiedCaller) -> bool:
    return caller.role in ("admin", "member") or caller.approver


def _strict_pos_int(value: object) -> int | None:
    if type(value) is int and value >= 1:
        return value
    return None


def _clean_text(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = value.strip()
    if not text or len(text) > MAX_VALUE_LEN:
        return None
    return text


_ALL_PARTS = ("mic", "speaker", "screen", "button", "light", "buzzer", "scale", "temperature")


class ListsService:
    """Connects verified phone callers to enabled home collections via RecordsService."""

    def __init__(self, records: RecordsService, registry: Registry) -> None:
        self._records = records
        self._registry = registry

    def _collections_of(self, home_id: str) -> list[str]:
        cols: set[str] = set()
        for item in self._registry.offered_on(home_id, _ALL_PARTS):
            cols.update(item.collections)
        return sorted(cols)

    def _snapshot(self, home_id: str) -> dict[str, Any]:
        cols = self._collections_of(home_id)
        return {
            "collections": {
                col: [
                    {"entry_id": e.entry_id, "value": e.value, "revision": e.revision}
                    for e in self._records.read(home_id, col)
                ]
                for col in cols
            }
        }

    def read_lists(self, caller: object) -> tuple[int, dict[str, Any]]:
        """Handle GET /lists for verified phone callers."""
        who = cast("VerifiedCaller", caller)
        if not _is_phone(who):
            return HTTP_FORBIDDEN, {"error": "phone_only"}
        return HTTP_OK, self._snapshot(who.home_id)

    def mutate(
        self, caller: object, collection: str, body: dict[str, object]
    ) -> tuple[int, dict[str, Any]]:
        """Handle POST /lists/{collection}/mutate with strict validation and revision guards."""
        who = cast("VerifiedCaller", caller)
        if not _is_phone(who):
            return HTTP_FORBIDDEN, {"error": "phone_only"}
        if collection not in self._collections_of(who.home_id):
            return HTTP_NOT_FOUND, {"error": "unknown_collection"}
        if not set(body).issubset(_ALLOWED_KEYS):
            return HTTP_BAD_REQUEST, {"error": "unknown_field"}
        handlers = {
            "add": self._do_add,
            "edit": self._do_edit,
            "remove": self._do_remove,
            "clear": self._do_clear,
        }
        action = body.get("action")
        handler = handlers.get(action) if isinstance(action, str) else None
        if handler is None:
            return HTTP_BAD_REQUEST, {"error": "invalid_action"}
        return handler(who, collection, body)

    def _do_add(
        self, caller: VerifiedCaller, collection: str, body: dict[str, object]
    ) -> tuple[int, dict[str, Any]]:
        value = _clean_text(body.get("value"))
        if value is None:
            return HTTP_BAD_REQUEST, {"error": "invalid_value"}
        raw_req = body.get("request_id")
        req_id = raw_req.strip() if isinstance(raw_req, str) and raw_req.strip() else ""
        if not req_id:
            req_id = f"phone-{secrets.token_hex(8)}"
        rid = receipt_for(caller.home_id, caller.patch_id, req_id)
        out = self._records.add(caller.home_id, collection, value, dedupe=True, receipt_id=rid)
        return HTTP_OK, {**self._snapshot(caller.home_id), "changed": out.added}

    def _do_edit(
        self, caller: VerifiedCaller, collection: str, body: dict[str, object]
    ) -> tuple[int, dict[str, Any]]:
        entry_id = _clean_text(body.get("entry_id"))
        value = _clean_text(body.get("value"))
        rev = _strict_pos_int(body.get("expected_revision"))
        if entry_id is None or value is None or rev is None:
            return HTTP_BAD_REQUEST, {"error": "invalid_edit"}
        ok = self._records.edit_entry_if(
            caller.home_id, collection, entry_id, value, expected_revision=rev
        )
        if not ok:
            return HTTP_CONFLICT, {**self._snapshot(caller.home_id), "error": "conflict"}
        return HTTP_OK, {**self._snapshot(caller.home_id), "changed": True}

    def _do_remove(
        self, caller: VerifiedCaller, collection: str, body: dict[str, object]
    ) -> tuple[int, dict[str, Any]]:
        entry_id = _clean_text(body.get("entry_id"))
        rev = _strict_pos_int(body.get("expected_revision"))
        if entry_id is None or rev is None:
            return HTTP_BAD_REQUEST, {"error": "invalid_remove"}
        ok = self._records.remove_entry(caller.home_id, collection, entry_id, expected_revision=rev)
        if not ok:
            return HTTP_CONFLICT, {**self._snapshot(caller.home_id), "error": "conflict"}
        return HTTP_OK, {**self._snapshot(caller.home_id), "changed": True}

    def _do_clear(
        self, caller: VerifiedCaller, collection: str, body: dict[str, object]
    ) -> tuple[int, dict[str, Any]]:
        if body.get("confirm") is not True:
            return HTTP_BAD_REQUEST, {"error": "confirm_required"}
        count = self._records.clear(caller.home_id, collection)
        return HTTP_OK, {**self._snapshot(caller.home_id), "changed": count > 0}
