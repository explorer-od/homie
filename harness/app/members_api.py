"""Authenticated admin member-code and patch-ownership API (018 R4)."""

from collections.abc import Mapping
from typing import cast

from harness.front_door.door import FrontDoor, VerifiedCaller
from harness.front_door.owners import OwnerError

_CODE_FIELDS = frozenset({"member"})
_OWNERSHIP_FIELDS = frozenset({"patch_id", "personal", "people"})


class MembersService:
    """Admin-only member pairing codes and patch ownership management per home."""

    def __init__(self, front_door: FrontDoor) -> None:
        self._door = front_door

    def _snapshot(self, home_id: str) -> dict[str, object]:
        return {
            "members": list(self._door.people(home_id)),
            "patches": self._door.list_patches(home_id),
        }

    def _issue_code(
        self, home_id: str, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        if not set(body) <= _CODE_FIELDS:
            return 400, {"error": "unknown_fields"}
        raw = body.get("member")
        if not isinstance(raw, str) or not raw.strip():
            return 400, {"error": "invalid_member"}
        try:
            code = self._door.issue_code(home_id, member=raw)
        except OwnerError:
            return 400, {"error": "invalid_member"}
        return 200, {"member": raw, "code": code}

    def _set_ownership(
        self, home_id: str, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        if not set(body) <= _OWNERSHIP_FIELDS:
            return 400, {"error": "unknown_fields"}
        patch_id = body.get("patch_id")
        personal = body.get("personal")
        raw_people = body.get("people")
        if (
            not isinstance(patch_id, str)
            or not patch_id.strip()
            or not isinstance(personal, bool)
            or not isinstance(raw_people, list)
        ):
            return 400, {"error": "invalid_ownership"}
        names: list[str] = []
        for entry in cast("list[object]", raw_people):
            if not isinstance(entry, str) or not entry.strip():
                return 400, {"error": "invalid_ownership"}
            names.append(entry)
        try:
            self._door.set_ownership(home_id, patch_id, names, personal=personal)
        except OwnerError:
            return 400, {"error": "invalid_ownership"}
        return 200, self._snapshot(home_id)

    def handle(
        self, caller: object, action: str, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        """Dispatch admin-only member and patch management actions."""
        if not isinstance(caller, VerifiedCaller) or caller.role != "admin" or not caller.approver:
            return 403, {"error": "admin_required"}
        if action == "patches":
            return 200, self._snapshot(caller.home_id)
        if action == "code":
            return self._issue_code(caller.home_id, body)
        if action == "ownership":
            return self._set_ownership(caller.home_id, body)
        return 404, {"error": "unknown_action"}
