"""Admin-only live skill preview, enable, disable, and removal routes (016 T03, R1/R13)."""

from pydantic import ValidationError

from contracts.generated.homie_item_1 import Item
from harness.app.request_log import RequestLog
from harness.front_door.door import VerifiedCaller
from harness.registry.registry import Registry

HTTP_OK = 200
HTTP_BAD_REQUEST = 400
HTTP_FORBIDDEN = 403
HTTP_NOT_FOUND = 404


def _is_admin(caller: VerifiedCaller) -> bool:
    return caller.role == "admin" or caller.approver


def _parse_item(body: dict[str, object]) -> Item | None:
    try:
        item = Item.model_validate(body)
    except ValidationError:
        return None
    if len({ab.id for ab in item.abilities}) != len(item.abilities):
        return None
    return item


def _item_id_from(body: dict[str, object]) -> str:
    raw = body.get("item_id")
    if isinstance(raw, str):
        clean = raw.strip()
        if clean and clean == raw:
            return clean
    return ""


class ItemsService:
    """Allows a household admin to preview, enable, disable, and remove skills live."""

    def __init__(self, registry: Registry, told: RequestLog) -> None:
        self._registry = registry
        self._told = told

    def _preview(
        self, caller: VerifiedCaller, body: dict[str, object]
    ) -> tuple[int, dict[str, object]]:
        item = _parse_item(body)
        if item is None:
            return HTTP_BAD_REQUEST, {"error": "invalid_item"}
        home = caller.home_id
        abilities: list[dict[str, object]] = [
            {
                "id": ab.id,
                "about": ab.about,
                "action": ab.action,
                "effect": ab.effect,
                "leaves": ab.leaves,
                "receiver": ab.receiver,
                "undo": ab.undo,
            }
            for ab in item.abilities
        ]
        self._told.trail(caller, f"items:preview:{item.id}").say(
            "request.answered", status="done", ms=0
        )
        return HTTP_OK, {
            "item_id": item.id,
            "title": item.title,
            "kind": item.kind,
            "already_installed": bool(self._registry.digest(home, item.id)),
            "enabled": self._registry.is_enabled(home, item.id),
            "abilities": abilities,
        }

    def _enable(
        self, caller: VerifiedCaller, body: dict[str, object]
    ) -> tuple[int, dict[str, object]]:
        home = caller.home_id
        if "format" in body:
            item = _parse_item(body)
            if item is None:
                return HTTP_BAD_REQUEST, {"error": "invalid_item"}
            digest = self._registry.install(home, item)
            self._registry.switch_on(home, item.id)
            self._told.trail(caller, f"items:enable:{item.id}").say(
                "request.answered", status="done", ms=0
            )
            return HTTP_OK, {"item_id": item.id, "digest": digest, "enabled": True}
        item_id = _item_id_from(body)
        if not item_id:
            return HTTP_BAD_REQUEST, {"error": "invalid_item_id"}
        if not self._registry.switch_on(home, item_id):
            return HTTP_NOT_FOUND, {"error": "item_not_found"}
        self._told.trail(caller, f"items:enable:{item_id}").say(
            "request.answered", status="done", ms=0
        )
        return HTTP_OK, {
            "item_id": item_id,
            "digest": self._registry.digest(home, item_id),
            "enabled": True,
        }

    def _disable(
        self, caller: VerifiedCaller, body: dict[str, object]
    ) -> tuple[int, dict[str, object]]:
        item_id = _item_id_from(body)
        if not item_id:
            return HTTP_BAD_REQUEST, {"error": "invalid_item_id"}
        if not self._registry.switch_off(caller.home_id, item_id):
            return HTTP_NOT_FOUND, {"error": "item_not_found"}
        self._told.trail(caller, f"items:disable:{item_id}").say(
            "request.answered", status="done", ms=0
        )
        return HTTP_OK, {"item_id": item_id, "enabled": False}

    def _remove(
        self, caller: VerifiedCaller, body: dict[str, object]
    ) -> tuple[int, dict[str, object]]:
        item_id = _item_id_from(body)
        if not item_id:
            return HTTP_BAD_REQUEST, {"error": "invalid_item_id"}
        if not self._registry.remove(caller.home_id, item_id):
            return HTTP_NOT_FOUND, {"error": "item_not_found"}
        self._told.trail(caller, f"items:remove:{item_id}").say(
            "request.answered", status="done", ms=0
        )
        return HTTP_OK, {"item_id": item_id, "removed": True}

    def handle(
        self, caller: VerifiedCaller, action: str, body: dict[str, object]
    ) -> tuple[int, dict[str, object]]:
        """Dispatch an authenticated POST /items/{action} request."""
        if not _is_admin(caller):
            self._told.trail(caller, f"items:denied:{action}").say(
                "request.refused", reason="not_allowed"
            )
            return HTTP_FORBIDDEN, {"error": "admin_required"}
        handlers = {
            "preview": self._preview,
            "enable": self._enable,
            "disable": self._disable,
            "remove": self._remove,
        }
        fn = handlers.get(action)
        if fn is None:
            return HTTP_NOT_FOUND, {"error": "unknown_action"}
        return fn(caller, body)
