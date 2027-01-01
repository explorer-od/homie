"""End-to-end runtime test: skill-declared clarification units across restart (016 R5)."""

from pathlib import Path

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.clarify_flow import declared_units
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings

_KEY = "f" * 64


def _rt(tmp_path: Path) -> HomieRuntime:
    return HomieRuntime(
        Settings(
            host="127.0.0.1",
            port=0,
            data_dir=tmp_path / "data",
            master_key=_KEY,
            bootstrap_home="home-garden",
            named_homes=("home-garden",),
        )
    )


def _garden_skill() -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "home.garden",
            "title": "Garden Watering",
            "version": "1.0.0",
            "kind": "skill",
            "needs_parts": ["mic"],
            "collections": ["watering"],
            "units": ["cycle", "cycles"],
            "abilities": [
                {
                    "id": "home.garden.water",
                    "action": "collection.add",
                    "collection": "watering",
                    "dedupe": True,
                    "phrases": [
                        {
                            "language": "en",
                            "pattern": r"^water (?P<entry>.+)$",
                            "reply_done": "Scheduled {entry}.",
                            "reply_exists": "{entry} already scheduled.",
                            "reply_failed": "Could not schedule.",
                        }
                    ],
                }
            ],
        }
    )


def _timer_skill() -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "home.timer",
            "title": "Kitchen Timer",
            "version": "1.0.0",
            "kind": "skill",
            "needs_parts": ["mic"],
            "collections": ["timers"],
            "units": ["minute", "minutes"],
            "abilities": [
                {
                    "id": "home.timer.add",
                    "action": "collection.add",
                    "collection": "timers",
                    "dedupe": True,
                    "phrases": [
                        {
                            "language": "en",
                            "pattern": r"^timer (?P<entry>.+)$",
                            "reply_done": "Timer {entry}.",
                            "reply_exists": "{entry} exists.",
                            "reply_failed": "Failed.",
                        }
                    ],
                }
            ],
        }
    )


def _req(req_id: str, text: str, conv_id: str = "", q_id: str = "") -> Request:
    return Request(
        format="homie.request/1",
        request_id=req_id,
        text=text,
        language="en",
        held=True,
        conversation_id=conv_id,
        question_id=q_id,
    )


def test_app_016_unrelated_skill_units_wire_end_to_end_across_restart(tmp_path: Path) -> None:
    """016 R5: Garden skill units flow through ask, restart, reject shopping, and bind field."""
    rt1 = _rt(tmp_path)
    for skill in (_garden_skill(), _timer_skill()):
        rt1.registry.install("home-garden", skill)
        rt1.registry.switch_on("home-garden", skill.id)
    code = rt1.front_door.issue_code("home-garden")
    paired = rt1.front_door.pair(
        Pair(format="homie.pair/1", code=code, label="patio", parts=["mic", "speaker"]),
        source="patio",
    )
    patch = rt1.front_door.verify(paired.token, source="patio")

    # Ask with a second number ("zone 2") that must remain unchanged.
    asked = rt1.handle_request(patch, _req("g1", "water zone 2 for 3 cycles?"))
    assert asked.status == "ask"
    assert asked.conversation_id
    assert asked.question_id

    # Restart runtime on the same encrypted SQLCipher store.
    rt2 = _rt(tmp_path)

    # Unrelated timer skill's units ("5 minutes") and shopping ("2 bottles") are BOTH rejected.
    for bad_reply, req_id in (("2 bottles", "g2"), ("5 minutes", "g2b")):
        rejected = rt2.handle_request(
            patch, _req(req_id, bad_reply, asked.conversation_id, asked.question_id)
        )
        assert rejected.status == "ask"
    assert rt2.records.read("home-garden", "watering") == []

    # Skill-declared unit ("5 cycles") replaces ONLY "3 cycles", preserving "zone 2".
    done = rt2.handle_request(
        patch, _req("g3", "5 cycles", asked.conversation_id, asked.question_id)
    )
    assert done.status == "done"
    assert [e.value for e in rt2.records.read("home-garden", "watering")] == ["zone 2 for 5 cycles"]


def test_app_016_two_skills_matching_same_phrase_never_pool_units(tmp_path: Path) -> None:
    """016 R5: Overlapping phrase patterns across two skills never pool units together."""
    rt = _rt(tmp_path)
    for skill_id, col, units in (
        ("home.a", "col_a", ["cycle", "cycles"]),
        ("home.b", "col_b", ["minute", "minutes"]),
    ):
        skill = Item.model_validate(
            {
                "format": "homie.item/1",
                "id": skill_id,
                "title": skill_id,
                "version": "1.0.0",
                "kind": "skill",
                "needs_parts": ["mic"],
                "collections": [col],
                "units": units,
                "abilities": [
                    {
                        "id": f"{skill_id}.run",
                        "action": "collection.add",
                        "collection": col,
                        "phrases": [
                            {
                                "language": "en",
                                "pattern": r"^run (?P<entry>.+)$",
                                "reply_done": "Ran {entry}.",
                                "reply_failed": "Failed.",
                            }
                        ],
                    }
                ],
            }
        )
        rt.registry.install("home-garden", skill)
        rt.registry.switch_on("home-garden", skill.id)

    # Ambiguous overlap without selected item_id refuses to pool units.
    assert declared_units(rt.registry, "home-garden", ("mic",), "run 3 cycles?") == ()
    # Selecting a specific item_id returns ONLY that skill's units.
    assert declared_units(
        rt.registry, "home-garden", ("mic",), "run 3 cycles?", item_id="home.a"
    ) == ("cycles", "cycle")


def test_app_016_declared_units_empty_unknown_and_unitless_return_empty(tmp_path: Path) -> None:
    """016 R5: Blank text, unknown item_id, and skills without units return an empty tuple."""
    rt = _rt(tmp_path)
    assert declared_units(rt.registry, "home-garden", ("mic",), "run 3", item_id="missing") == ()
    unitless = Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "home.plain",
            "title": "Plain",
            "version": "1.0.0",
            "kind": "skill",
            "needs_parts": ["mic"],
            "collections": ["plain"],
            "abilities": [],
        }
    )
    rt.registry.install("home-garden", unitless)
    rt.registry.switch_on("home-garden", unitless.id)
    assert declared_units(rt.registry, "home-garden", ("mic",), "?") == ()
    assert declared_units(rt.registry, "home-garden", ("mic",), "", item_id="home.plain") == ()
