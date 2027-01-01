"""Clarification deferral, localized hedge, and quantity replacement tests (015 T06, R4/R5)."""

from pathlib import Path

from contracts.generated.homie_item_1 import (
    Item,
)
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.test_clarify_live_015 import HOME, MASTER
from harness.delivery.clarify import bind_reply_text, is_valid_answer
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig


def _make_rt(tmp_path: Path) -> HomieRuntime:
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME,
        engine=EngineSettings(kind="off", config=JobConfig()),
    )
    rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1000.0))
    item = Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "demo.notes",
            "title": "Demo Notes",
            "version": "1.0.0",
            "kind": "skill",
            "needs_parts": ["mic"],
            "collections": ["notes"],
            "units": ["bottle", "bottles", "bag", "bags", "box", "boxes"],
            "abilities": [
                {
                    "id": "demo.notes.save",
                    "action": "collection.add",
                    "collection": "notes",
                    "dedupe": True,
                    "phrases": [
                        {
                            "language": "en",
                            "pattern": r"^save (?P<entry>.+)$",
                            "reply_done": "Saved {entry}.",
                            "reply_exists": "{entry} already saved.",
                            "reply_failed": "Could not save.",
                        }
                    ],
                }
            ],
        }
    )
    rt.registry.install(HOME, item)
    rt.registry.switch_on(HOME, "demo.notes")
    return rt


def _pair_kitchen(rt: HomieRuntime) -> VerifiedCaller:
    code = rt.front_door.issue_code(HOME)
    paired = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label="kitchen", parts=["mic", "speaker"])
    )
    return rt.front_door.verify(paired.token)


def _ask_and_reply(
    rt: HomieRuntime,
    kitchen: VerifiedCaller,
    ask_text: str,
    reply_text: str,
    reply_lang: str = "en",
) -> tuple[str, str, str, str]:
    asked = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-ask-1",
            text=ask_text,
            language="en",
            held=True,
        ),
    )
    assert asked.status == "ask"
    ans = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-rep-2",
            text=reply_text,
            language=reply_lang,
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    return ans.status, ans.conversation_id, asked.conversation_id, ans.question_id


def test_del1_maybe_later_no_write(tmp_path: Path) -> None:
    """Replying 'maybe later' to 'save shampoo?' asks again with zero durable writes."""
    rt = _make_rt(tmp_path)
    kitchen = _pair_kitchen(rt)
    status, conv, orig_conv, qid = _ask_and_reply(rt, kitchen, "save shampoo?", "maybe later")
    assert status == "ask"
    assert conv == orig_conv
    assert qid == "r-ask-1"
    assert rt.records.read(HOME, "notes") == []


def test_del1_not_now_no_write(tmp_path: Path) -> None:
    """Replying 'not now' to 'save shampoo?' never writes a note."""
    rt = _make_rt(tmp_path)
    kitchen = _pair_kitchen(rt)
    status, _, _, _ = _ask_and_reply(rt, kitchen, "save shampoo?", "not now")
    assert status in ("ask", "refused")
    assert rt.records.read(HOME, "notes") == []


def test_del1_localized_defer_no_write(tmp_path: Path) -> None:
    """Hindi and Marathi deferrals with punctuation leave zero notes written."""
    for lang, reply_text in (("hi", "बाद में!"), ("mr", "नंतर.")):
        rt = _make_rt(tmp_path / lang)
        kitchen = _pair_kitchen(rt)
        status, _, _, _ = _ask_and_reply(rt, kitchen, "save shampoo?", reply_text, reply_lang=lang)
        assert status in ("ask", "refused")
        assert rt.records.read(HOME, "notes") == []


def test_del1_replace_existing_quantity(tmp_path: Path) -> None:
    """Replying '2 bottles' to 'save shampoo 1 bottle?' replaces the old quantity."""
    rt = _make_rt(tmp_path)
    kitchen = _pair_kitchen(rt)
    status, _, _, _ = _ask_and_reply(rt, kitchen, "save shampoo 1 bottle?", "2 bottles")
    assert status == "done"
    assert [entry.value for entry in rt.records.read(HOME, "notes")] == ["shampoo 2 bottles"]


def test_del1_mixed_confirm_and_defer_no_write(tmp_path: Path) -> None:
    """Mixed confirmation + deferral ('Yes, maybe later', 'हो, नंतर') keeps pending with 0 writes."""
    cases = (("en", "Yes, maybe later"), ("mr", "हो, नंतर"), ("hi", "हाँ, बाद में"))
    for lang, reply_text in cases:
        rt = _make_rt(tmp_path / lang)
        kitchen = _pair_kitchen(rt)
        status, conv, orig_conv, qid = _ask_and_reply(
            rt, kitchen, "save shampoo?", reply_text, reply_lang=lang
        )
        assert status == "ask"
        assert conv == orig_conv
        assert qid == "r-ask-1"
        assert rt.records.read(HOME, "notes") == []


def test_del1_time_deferral_not_treated_as_quantity(tmp_path: Path) -> None:
    """Replying '2 minutes' or '5 hours' to 'save shampoo 1 bottle?' stays pending with 0 writes."""
    for reply_text in ("2 minutes", "5 hours"):
        rt = _make_rt(tmp_path / reply_text.replace(" ", "_"))
        kitchen = _pair_kitchen(rt)
        status, conv, orig_conv, qid = _ask_and_reply(
            rt, kitchen, "save shampoo 1 bottle?", reply_text
        )
        assert status == "ask"
        assert conv == orig_conv
        assert qid == "r-ask-1"
        assert rt.records.read(HOME, "notes") == []


def test_del1_correction_preserves_numbered_names(tmp_path: Path) -> None:
    """016 R5: An identifier preceding a quantity stays intact."""
    rt = _make_rt(tmp_path)
    kitchen = _pair_kitchen(rt)
    status, _, _, _ = _ask_and_reply(rt, kitchen, "save room 7 soap 1 bottle?", "2 bottles")
    assert status == "done"
    assert [entry.value for entry in rt.records.read(HOME, "notes")] == ["room 7 soap 2 bottles"]


def test_del1_two_quantities_require_a_field_choice(tmp_path: Path) -> None:
    """016 R5: A bare correction cannot choose between two quantities."""
    rt = _make_rt(tmp_path)
    kitchen = _pair_kitchen(rt)
    status, conv, original, _ = _ask_and_reply(rt, kitchen, "save 2 bags and 3 boxes?", "4")
    assert (status, conv) == ("ask", original)
    assert rt.records.read(HOME, "notes") == []


def test_del1_measured_reply_preserves_bare_identifier_number() -> None:
    """016 R5: Replying '2 bottles' to 'room 4' appends instead of overwriting '4'."""
    units = ("bottle", "bottles")
    assert is_valid_answer("2 bottles", (), "room 4", units=units) is True
    assert bind_reply_text("room 4", "2 bottles", units=units) == "room 4 2 bottles"
    assert bind_reply_text("shampoo 1", "2") == "shampoo 2"
