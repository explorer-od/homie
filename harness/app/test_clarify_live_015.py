"""Live runtime clarification ask, reply, suspension and erase tests (015 T06, R4/DEL-1)."""

import threading
from pathlib import Path

from contracts.generated.homie_item_1 import (
    Item,
)
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.delivery.clarify import Clarification, ClarificationBook, ReplyInput
from harness.front_door.door import VerifiedCaller
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.runner.job_types import JobConfig

HOME = "home-clarify"
MASTER = "test-master-secret-015-t06-live"


def _notes_item() -> Item:
    return Item.model_validate(
        {
            "format": "homie.item/1",
            "id": "demo.notes",
            "title": "Demo Notes",
            "version": "1.0.0",
            "kind": "skill",
            "needs_parts": ["mic"],
            "collections": ["notes"],
            "units": ["bottle", "bottles"],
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


def _make_runtime(tmp_path: Path) -> HomieRuntime:
    settings = Settings(
        host="127.0.0.1",
        port=8080,
        data_dir=tmp_path / "data",
        master_key=MASTER,
        bootstrap_home=HOME,
        engine=EngineSettings(kind="off", config=JobConfig()),
    )
    rt = HomieRuntime(settings, store=FakeStore(), clock=FakeClock(1000.0))
    item = _notes_item()
    rt.registry.install(HOME, item)
    rt.registry.switch_on(HOME, item.id)
    return rt


def test_del1_runtime_asks_and_routes_clarification_reply(tmp_path: Path) -> None:
    """Ambiguous request asks via ClarificationBook and routes the follow-up reply cleanly."""
    rt = _make_runtime(tmp_path)
    code = rt.front_door.issue_code(HOME)
    paired = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label="kitchen", parts=["mic", "speaker", "screen"])
    )
    patch = rt.front_door.verify(paired.token)

    asked = rt.handle_request(
        patch,
        Request(
            format="homie.request/1",
            request_id="r-ask-1",
            text="save shampoo?",
            language="en",
            held=True,
        ),
    )
    assert asked.status == "ask"
    assert asked.conversation_id == "conv-r-ask-1"
    assert asked.question_id == "r-ask-1"

    replied = rt.handle_request(
        patch,
        Request(
            format="homie.request/1",
            request_id="r-rep-1",
            text="yes, shampoo",
            language="en",
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    assert replied.status == "done"
    assert "shampoo" in replied.shown

    dup = rt.handle_request(
        patch,
        Request(
            format="homie.request/1",
            request_id="r-rep-2",
            text="yes, shampoo",
            language="en",
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    assert dup.status == "failed"


def test_del2_runtime_private_refusal_suspension_and_erase(tmp_path: Path) -> None:
    """Private unclaimed reply is refused, silent patch suspends, and home erase clears book."""
    rt = _make_runtime(tmp_path)
    code = rt.front_door.issue_code(HOME)
    patch = rt.front_door.verify(
        rt.front_door.pair(
            Pair(format="homie.pair/1", code=code, label="k", parts=["mic", "speaker", "screen"])
        ).token
    )
    rt.clarifications.ask(
        Clarification(
            HOME,
            "conv-priv",
            "q-priv",
            "j-priv",
            patch.patch_id,
            "Account?",
            ("P",),
            1500.0,
            private=True,
        )
    )
    refused = rt.clarifications.reply(
        ReplyInput(HOME, "conv-priv", "q-priv", "P", 1050.0, person="ravi", patch_id=patch.patch_id)
    )
    assert refused.status == "forbidden"

    silent_code = rt.front_door.issue_code(HOME)
    silent = rt.front_door.verify(
        rt.front_door.pair(
            Pair(format="homie.pair/1", code=silent_code, label="s", parts=["mic"])
        ).token
    )
    sus = rt.handle_request(
        silent,
        Request(
            format="homie.request/1",
            request_id="r-sus",
            text="save soap?",
            language="en",
            held=True,
        ),
    )
    assert sus.status == "ask"
    assert sus.spoken == ""
    assert sus.shown == ""

    rt.front_door.erase_home(HOME)
    rt.clarifications.ask(
        Clarification(HOME, "conv-ae", "q-ae", "j-ae", patch.patch_id, "Ignored?", (), 1500.0)
    )
    assert (
        rt.clarifications.reply(ReplyInput(HOME, "conv-priv", "q-priv", "x", 1050.0)).status
        == "unknown"
    )


def test_del1_other_patch_cannot_consume_open_question_and_reply_resumes_job(
    tmp_path: Path,
) -> None:
    """Another patch cannot consume kitchen's question; kitchen's reply resumes and saves."""
    rt = _make_runtime(tmp_path)
    c_k = rt.front_door.issue_code(HOME)
    c_b = rt.front_door.issue_code(HOME)
    kitchen = rt.front_door.verify(
        rt.front_door.pair(
            Pair(format="homie.pair/1", code=c_k, label="kitchen", parts=["mic", "speaker"])
        ).token
    )
    bath = rt.front_door.verify(
        rt.front_door.pair(
            Pair(format="homie.pair/1", code=c_b, label="bath", parts=["mic", "speaker"])
        ).token
    )
    asked = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-k1",
            text="save shampoo?",
            language="en",
            held=True,
        ),
    )
    assert asked.status == "ask"

    # Unrelated patch in same home is refused without consuming the open question.
    intruder = rt.handle_request(
        bath,
        Request(
            format="homie.request/1",
            request_id="r-b1",
            text="yes",
            language="en",
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    assert intruder.status == "refused"

    # Original kitchen patch can still answer, which resumes and persists "shampoo".
    ok = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-k2",
            text="yes",
            language="en",
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    assert ok.status == "done"
    assert [entry.value for entry in rt.records.read(HOME, "notes")] == ["shampoo"]


def test_del1_concurrent_replies_have_one_winner(tmp_path: Path) -> None:
    """Two concurrent replies to the same open question produce exactly one winner."""
    rt = _make_runtime(tmp_path)
    rt.clarifications.ask(
        Clarification(HOME, "conv-race", "q-race", "j-race", "p-1", "Save?", (), 1500.0)
    )
    results: list[str] = []
    barrier = threading.Barrier(2)

    def worker(val: str) -> None:
        barrier.wait()
        m = rt.clarifications.reply(
            ReplyInput(HOME, "conv-race", "q-race", val, 1050.0, patch_id="p-1")
        )
        results.append(m.status)

    t1 = threading.Thread(target=worker, args=("yes",))
    t2 = threading.Thread(target=worker, args=("yes",))
    t1.start()
    t2.start()
    t1.join(timeout=5.0)
    t2.join(timeout=5.0)
    assert sorted(results) == ["accepted", "duplicate"]


def _pair_kitchen(rt: HomieRuntime) -> VerifiedCaller:
    code = rt.front_door.issue_code(HOME)
    paired = rt.front_door.pair(
        Pair(format="homie.pair/1", code=code, label="kitchen", parts=["mic", "speaker"])
    )
    return rt.front_door.verify(paired.token)


def test_del1_cancel_has_zero_effects(tmp_path: Path) -> None:
    """Replying 'no, cancel' to 'save shampoo?' cancels the job with zero saved items."""
    rt = _make_runtime(tmp_path)
    kitchen = _pair_kitchen(rt)
    asked = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-c1",
            text="save shampoo?",
            language="en",
            held=True,
        ),
    )
    assert asked.status == "ask"
    cancelled = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-c2",
            text="no, cancel",
            language="en",
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    assert cancelled.status == "refused"
    assert rt.records.read(HOME, "notes") == []


def test_del1_ambiguous_reply_asks_again(tmp_path: Path) -> None:
    """An ambiguous reply keeps the question open, writes nothing, and asks again."""
    rt = _make_runtime(tmp_path)
    kitchen = _pair_kitchen(rt)
    asked = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-a1",
            text="save shampoo?",
            language="en",
            held=True,
        ),
    )
    again = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-a2",
            text="maybe",
            language="en",
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    assert again.status == "ask"
    assert again.conversation_id == asked.conversation_id
    assert again.question_id == asked.question_id
    assert rt.records.read(HOME, "notes") == []


def test_del1_changed_quantity_uses_reply_and_preserves_job_after_restart(tmp_path: Path) -> None:
    """A reply changing quantity binds the reply value and original job ID across restart."""
    rt = _make_runtime(tmp_path)
    kitchen = _pair_kitchen(rt)
    asked = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-orig-42",
            text="save shampoo?",
            language="en",
            held=True,
        ),
    )
    assert asked.status == "ask"
    # Restart: fresh ClarificationBook on the same persisted RecordsService.
    rt.clarifications = ClarificationBook(rt.records)
    done = rt.handle_request(
        kitchen,
        Request(
            format="homie.request/1",
            request_id="r-reply-43",
            text="2 bottles",
            language="en",
            held=True,
            conversation_id=asked.conversation_id,
            question_id=asked.question_id,
        ),
    )
    assert done.status == "done"
    assert done.request_id == "r-orig-42"
    assert [entry.value for entry in rt.records.read(HOME, "notes")] == ["shampoo 2 bottles"]
