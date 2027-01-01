"""Authenticated admin member-code and patch-ownership API (018 R4)."""

from collections.abc import Mapping

from harness.front_door.door import FrontDoor


class MembersService:
    """Stub for red: test collection."""

    def __init__(self, front_door: FrontDoor) -> None:
        self._door = front_door

    def handle(
        self, caller: object, action: str, body: Mapping[str, object]
    ) -> tuple[int, dict[str, object]]:
        """Unimplemented in red: commit."""
        raise NotImplementedError("members api not implemented yet")
