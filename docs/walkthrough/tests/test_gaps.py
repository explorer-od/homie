"""What homie can't do today, shown on its web server with the encrypted store. A gap in `words/gaps.json` that says
“seen in a run” names one of these tests, a promise about a recorded run, or a test of homie's own.

Each test fails on the day its gap is closed. Then the gap comes off the page.
"""

import importlib.util

import pytest

if importlib.util.find_spec("sqlcipher3") is None:
    pytest.skip("homie's own packages are needed", allow_module_level=True)

from mcp.server.mcpserver import MCPServer

from docs.walkthrough.record.house import HOME, PATCHES, House, hello, item, request
from docs.walkthrough.record.server import ServerHouse
from harness.adapters.mcp_client.client import McpTools
from harness.app.desk import NoEngine
from harness.app.engine_settings import EngineSettings
from harness.app.runtime import EngineLinks, HomieRuntime
from harness.app.settings import ConfigError, Settings
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore

PRICE = "demo.shop.price"
KITCHEN = PATCHES["kitchen"]


@pytest.fixture
def house() -> ServerHouse:
    made = ServerHouse()
    made.pair("kitchen", KITCHEN)
    made.pair("bathroom", PATCHES["bathroom"])
    for name in ("lists", "demo-shop"):
        made.add_skill(item(name))
    return made


def ask(house: ServerHouse, text: str, *script: list | str, at: str = "kitchen") -> dict:
    """Say one sentence, with the engine's choices written down."""
    house.engine.script = list(script)
    ask.count += 1
    return house.socket(at, request(f"q-{ask.count}", text))["sent"][-1]


ask.count = 0


def decide(house: ServerHouse, decision: str, *script: list | str) -> dict:
    """Answer the one question that waits on the phone."""
    if "phone" not in house.tokens:
        house.pair("phone", ["mic", "screen"], approver=True)
    waiting = house.socket("phone", hello(["mic", "screen"]))["sent"]
    house.engine.script = list(script)
    return house.socket("phone", {**waiting[0], "decision": decision})["sent"][-1]


def test_wlk14_gap_soft_failure(house: ServerHouse):
    house.shop.call = lambda *_, **__: '{"success": false, "error": "sold out"}'
    ask(house, "order soap", [(PRICE, "soap")])
    assert decide(house, "yes", "Ordered.")["status"] == "done"
    assert house.engine.goals[-1].past[0].outcome.status == "done"


def test_wlk14_gap_disk_full_words():
    house = House()
    house.pair("kitchen", KITCHEN)
    house.store.fail_full = True
    answer = house.socket("kitchen", hello(KITCHEN))["sent"][-1]
    assert answer["shown"] == "Message could not be understood."


def test_wlk14_gap_silent_errors(house: ServerHouse, monkeypatch: pytest.MonkeyPatch):
    def broken(*_: object, **__: object) -> None:
        raise RuntimeError("a fault inside homie")

    house.socket("not-a-key", source="10.0.0.9")
    monkeypatch.setattr(house.rt.planner, "plan", broken)
    assert ask(house, "Shampoo is over")["spoken"] == "I couldn't do that."
    assert house.logs == []


def test_wlk14_gap_part_unnamed(house: ServerHouse):
    house._settings, house.engine.script = EngineSettings(kind="off"), []
    house.restart()
    unknown = ask(house, "sing a song")["shown"]
    house.socket("kitchen", hello(["speaker", "screen"]))
    assert ask(house, "Shampoo is over")["shown"] == unknown


def test_wlk14_gap_no_phone(house: ServerHouse):
    answer = ask(house, "what does soap cost", [(PRICE, "soap")])
    assert "phone" not in house.tokens
    assert (answer["status"], answer["spoken"]) == ("ask", "I need a yes on the approving phone.")


def test_wlk14_gap_no_details(house: ServerHouse):
    ask(house, "what do things cost", [(PRICE, "")])
    house.pair("phone", ["mic", "screen"], approver=True)
    waiting = house.socket("phone", hello(["mic", "screen"]))["sent"]
    assert [one["details"] for one in waiting] == ["(no details)"]


def test_wlk14_gap_held_lost(house: ServerHouse):
    ask(house, "what does soap cost", [(PRICE, "soap")])
    decide(house, "yes", "Soap costs Rs 35.")
    house.restart()
    assert house.socket("kitchen", hello(KITCHEN))["sent"] == []


def test_wlk14_gap_code_restart(house: ServerHouse):
    code = house.rt.front_door.issue_code(HOME)
    house.restart()
    refused = house.post_pair(code, "fridge", ["screen"])
    assert refused == {"http": 401, "body": {"error": "unauthorized"}}


def test_wlk14_gap_same_name(house: ServerHouse):
    assert house.pair("kitchen", KITCHEN)["http"] == 200


def test_wlk14_gap_claims_parts(house: ServerHouse):
    assert ask(house, "Shampoo is over", at="bathroom")["shown"] == ""
    house.socket("bathroom", hello(["mic", "speaker", "screen"]))
    assert ask(house, "show the list", at="bathroom")["shown"] != ""


def test_wlk14_gap_one_argument():
    server, got = MCPServer("demo", log_level="CRITICAL"), []

    @server.tool()
    def cart(value: str = "", item: str = "", count: int = 0) -> str:
        """Put something in a cart."""
        got.append((value, item, count))
        return "ok"

    McpTools({"demo": server}).call("demo", "cart", "two soaps", deadline_s=5.0)
    assert got == [("two soaps", "", 0)]


def test_wlk14_gap_tool_review(house: ServerHouse):
    unknown = item("demo-shop")
    unknown["id"] = unknown["abilities"][0]["id"] = "made.shop"
    unknown["abilities"][0]["id"] += ".cart"
    unknown["abilities"][0]["tool"] = "cart"
    house.add_skill(unknown)
    answer = ask(house, "fill my cart", [("made.shop.cart", "soap")], "I couldn't.")
    assert (answer["status"], answer["lines"]) == ("refused", ["✗ soap"])
    assert "reason=unclassified_tool" in " ".join(house.logs)


def test_wlk14_gap_yes_per_call(house: ServerHouse):
    ask(house, "what do soap and shampoo cost", [(PRICE, "soap")])
    again = decide(house, "yes", [(PRICE, "shampoo")])
    assert (again["status"], again["waiting"]) == ("ask", True)


def test_wlk14_gap_engine_homes():
    settings = Settings(
        "127.0.0.1", 8080, engine=EngineSettings(kind="fake"), data_dir="", master_key="k" * 20
    )
    plain = HomieRuntime(
        settings, store=FakeStore(), clock=FakeClock(0.0), links=EngineLinks(NoEngine())
    )
    with pytest.raises(ConfigError, match="only a trial home"):
        plain.web_app()


def test_wlk14_gap_answer_elsewhere(house: ServerHouse):
    ask(house, "Shampoo is over", at="bathroom")
    assert house.socket("kitchen", hello(KITCHEN))["sent"] == []


def test_wlk14_gap_talk_memory(house: ServerHouse):
    ask(house, "should we buy shampoo", "Shall I order it?")
    ask(house, "yes, order it", "What should I order?")
    goal = house.engine.goals[-1]
    assert (goal.text, goal.past) == ("yes, order it", ())
