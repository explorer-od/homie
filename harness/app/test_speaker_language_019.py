"""Tests for 023 (replaces 019 R5): replies follow the speaker, with nothing remembered."""

from pathlib import Path

from contracts.generated.homie_item_1 import Item
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.adapters.adk.engine import INSTRUCTION
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock

_LISTS_MANIFEST = Path(__file__).resolve().parents[2] / "items/skills/lists/item.json"


def _req(req_id: str, text: str, *, conv: str = "c1", lang: str = "en") -> Request:
    return Request(
        format="homie.request/1",
        request_id=req_id,
        conversation_id=conv,
        text=text,
        language=lang,
        held=True,
    )


def _setup_two_homes(tmp_path: Path) -> tuple[HomieRuntime, VerifiedCaller, VerifiedCaller]:
    rt = HomieRuntime(
        Settings(
            host="127.0.0.1",
            port=0,
            data_dir=tmp_path / "data",
            master_key="speaker-lang-023-key",
            bootstrap_home="home-a",
            named_homes=("home-b",),
        ),
        clock=FakeClock(1_700_000_000.0),
    )
    lists_item = Item.model_validate_json(_LISTS_MANIFEST.read_text(encoding="utf-8"))
    patches: list[VerifiedCaller] = []
    for home in ("home-a", "home-b"):
        rt.registry.install(home, lists_item)
        rt.registry.switch_on(home, lists_item.id)
        tok = rt.front_door.pair(
            Pair(
                format="homie.pair/1",
                code=rt.front_door.issue_code(home),
                label="kitchen",
                parts=["mic", "speaker"],
            ),
            source=home,
        ).token
        patches.append(rt.front_door.verify(tok, source=home))
    return rt, patches[0], patches[1]


def test_app_023_fixed_replies_use_matched_phrase_language_and_remember_nothing(
    tmp_path: Path,
) -> None:
    """023 R1-R4: fixed replies follow matched phrase language, nothing remembered, two homes."""
    rt, patch_a, patch_b = _setup_two_homes(tmp_path)

    # Conversation in English: Marathi phrase replies in Marathi in home-a only.
    ans_mr = rt.handle_request(patch_a, _req("r1", "दूध संपले", conv="c1", lang="en"))
    assert (ans_mr.status, ans_mr.language) == ("done", "mr")
    assert [e.value for e in rt.records.read("home-a", "shopping")] == ["दूध"]
    assert rt.records.read("home-b", "shopping") == []

    # Same conversation: next words in English reply in English even if tagged Hindi.
    ans_en = rt.handle_request(patch_a, _req("r2", "milk is over", conv="c1", lang="hi"))
    assert (ans_en.status, ans_en.language) == ("done", "en")

    # Saying "Speak in Marathi" remembers nothing; next English request replies in English.
    ans_sw = rt.handle_request(patch_a, _req("r3", "Speak in Marathi", conv="c1", lang="en"))
    assert ans_sw.language == "en"
    ans_after = rt.handle_request(patch_a, _req("r4", "tea is over", conv="c1", lang="en"))
    assert (ans_after.status, ans_after.language) == ("done", "en")

    # Words with no matching phrase ("ok") keep the language the request arrived with.
    for lang in ("en", "hi", "mr"):
        ans_ok = rt.handle_request(patch_a, _req(f"ok-{lang}", "ok", conv="c1", lang=lang))
        assert ans_ok.language == lang

    # Question matching another language's phrase asks in the matched phrase's language.
    ans_q = rt.handle_request(patch_a, _req("r5", "साखर संपली?", conv="c1", lang="en"))
    assert (ans_q.status, ans_q.language) == ("ask", "mr")

    # Home-b works independently with Hindi phrase on an English-marked request.
    ans_b = rt.handle_request(patch_b, _req("b1", "नमक खत्म हो गया", conv="c1", lang="en"))
    assert (ans_b.status, ans_b.language) == ("done", "hi")
    assert [e.value for e in rt.records.read("home-b", "shopping")] == ["नमक"]


def test_adk_023_engine_instruction_follows_spoken_language_with_tag_fallback() -> None:
    """023 R2/R4: AI chooses language from the words, falling back to request tag when unclear."""
    low = INSTRUCTION.lower()
    assert "language of the" in low
    assert "tag:" in low
