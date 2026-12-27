"""A server without a byte left on its disk lets its patches in and answers them (HAR-3)."""

from pathlib import Path

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.adapters.test_sqlcipher_full_disk import no_room
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings

LISTS = Path(__file__).parents[2] / "items" / "skills" / "lists" / "item.json"


def _ask(runtime: HomieRuntime, key: str, text: str) -> tuple[str, str, list[str]]:
    """What a patch hears that shows its key and asks for something."""
    caller = runtime.front_door.verify(key)
    request = Request(format="homie.request/1", request_id=text, text=text, held=True)
    answer = runtime.handle_request(caller, request)
    return answer.status, answer.shown, answer.lines


def test_har3_on_a_full_disk_two_homes_are_let_in_and_told_what_was_not_saved(
    tmp_path: Path,
) -> None:
    runtime = HomieRuntime(Settings("127.0.0.1", 8080, tmp_path, "secret-key-for-tests-1234"))
    item = Item.model_validate_json(LISTS.read_text(encoding="utf-8"))
    keys: dict[str, str] = {}
    for home in ("home-a", "home-b"):
        runtime.registry.install(home, item)
        runtime.registry.switch_on(home, item.id)
        code = runtime.front_door.issue_code(home)
        pair = Pair(format="homie.pair/1", code=code, label=home, parts=["mic", "screen"])
        keys[home] = runtime.front_door.pair(pair).token
    assert _ask(runtime, keys["home-a"], "Shampoo is over") == (
        "done",
        "Added Shampoo to the list.",
        [],
    )
    with no_room():
        for key in keys.values():
            assert _ask(runtime, key, "Soap is over") == ("failed", "I couldn't save that.", [])
            assert _ask(runtime, key, "sing me a song")[0] == "unsupported"
        assert _ask(runtime, keys["home-a"], "show the list")[2] == ["Shampoo"]
    for key in keys.values():
        assert _ask(runtime, key, "Soap is over") == ("done", "Added Soap to the list.", [])
