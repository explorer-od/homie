"""Tests for context-aware clarification, claims and restart persistence (015 T06)."""

from harness.delivery.clarify import (
    Clarification,
    ClarificationBook,
    ReplyInput,
    choose_channel,
)
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService


def _question(
    conv_id: str = "conv-1",
    q_id: str = "q-1",
    *,
    job_id: str = "job-1",
    expires_at: float = 1200.0,
    private: bool = False,
) -> Clarification:
    return Clarification(
        home_id="home-1",
        conversation_id=conv_id,
        question_id=q_id,
        job_id=job_id,
        patch_id="patch-bath",
        prompt="Should I add shampoo to the shopping list or your cart?",
        options=("Shopping list", "Cart"),
        expires_at=expires_at,
        private=private,
    )


def test_del1_and_del2_clarification_adapts_to_working_outputs_and_private_claim() -> None:
    """Clarification follows live working outputs, degrades on speaker loss, and moves to phone."""
    assert choose_channel(("mic", "speaker")) == "spoken"
    assert choose_channel(("mic", "speaker", "screen")) == "audio_visual"
    assert choose_channel(("mic", "screen")) == "visual"
    assert choose_channel(("mic",)) == "suspended"
    assert choose_channel(("mic", "speaker", "screen"), private=True) == "phone"
    assert choose_channel(("mic", "speaker"), claimed_by="asha") == "phone"

    book = ClarificationBook()
    book.ask(_question())

    ch1, ans1 = book.deliver_question("home-1", "conv-1", ("mic", "speaker", "screen"), 1000.0) or (
        "suspended",
        None,
    )
    assert ch1 == "audio_visual"
    assert ans1 is not None
    assert ans1.conversation_id == "conv-1"
    assert ans1.question_id == "q-1"

    ch2, ans2 = book.deliver_question("home-1", "conv-1", ("mic", "screen"), 1010.0) or (
        "suspended",
        None,
    )
    assert ch2 == "visual"
    assert ans2 is not None
    assert ans2.spoken == ""

    ch3, ans3 = book.deliver_question("home-1", "conv-1", ("mic",), 1020.0) or ("phone", None)
    assert ch3 == "suspended"
    assert ans3 is None

    assert book.claim_private("home-1", "conv-1", "asha", eligible=_allow_asha) is True
    ch4, ans4 = book.deliver_question("home-1", "conv-1", ("mic", "speaker"), 1030.0) or (
        "suspended",
        None,
    )
    assert ch4 == "phone"
    assert ans4 is not None
    assert book.deliver_question("home-1", "conv-1", ("mic", "speaker"), 1300.0) is None
    assert book.claim_private("home-1", "missing", "asha", eligible=_allow_asha) is False


def test_del2_clarification_matches_conversations_replaces_and_rejects_stale_dup_expired() -> None:
    """Conversations stay isolated; stale, duplicate, expired, cancelled replies are rejected."""
    book = ClarificationBook()
    book.ask(_question("conv-a", "q-1", job_id="job-a", expires_at=1200.0))
    book.ask(_question("conv-b", "q-b1", job_id="job-b", expires_at=1200.0))
    book.ask(_question("conv-a", "q-2", job_id="job-a", expires_at=1200.0))

    assert (
        book.reply(
            ReplyInput("home-1", "conv-a", "q-1", "Cart", 1050.0, patch_id="patch-bath")
        ).status
        == "stale"
    )
    ok = book.reply(ReplyInput("home-1", "conv-a", "q-2", "Cart", 1050.0, patch_id="patch-bath"))
    assert ok.status == "accepted"
    assert ok.job_id == "job-a"
    assert ok.value == "Cart"
    assert (
        book.reply(
            ReplyInput("home-1", "conv-a", "q-2", "Cart", 1055.0, patch_id="patch-bath")
        ).status
        == "duplicate"
    )
    assert (
        book.reply(
            ReplyInput("home-1", "conv-b", "q-b1", "List", 1250.0, patch_id="patch-bath")
        ).status
        == "expired"
    )
    book.ask(_question("conv-c", "q-c1", job_id="job-c", expires_at=1200.0))
    assert book.cancel("home-1", "conv-c") is True
    assert book.cancel("home-1", "missing") is False
    assert (
        book.reply(
            ReplyInput("home-1", "conv-c", "q-c1", "List", 1050.0, patch_id="patch-bath")
        ).status
        == "cancelled"
    )
    assert (
        book.reply(
            ReplyInput("home-1", "unknown", "q-x", "List", 1050.0, patch_id="patch-bath")
        ).status
        == "unknown"
    )


def test_del1_other_person_cannot_answer_a_claimed_question() -> None:
    """Once Asha claims a question privately, another member's reply is refused."""
    book = ClarificationBook()
    book.ask(_question("conv-priv", "q-1", job_id="job-priv"))
    assert book.claim_private("home-1", "conv-priv", "asha", eligible=lambda p: p == "asha") is True

    # Ravi (or anonymous caller) cannot answer Asha's claimed question.
    for intruder in ("ravi", ""):
        refused = book.reply(
            ReplyInput("home-1", "conv-priv", "q-1", "Cart", 1050.0, person=intruder)
        )
        assert refused.status == "forbidden"
        assert refused.job_id == ""

    # Asha herself can still answer it once.
    accepted = book.reply(ReplyInput("home-1", "conv-priv", "q-1", "Cart", 1055.0, person="asha"))
    assert accepted.status == "accepted"
    assert accepted.job_id == "job-priv"


def _allow_asha(person: str) -> bool:
    return person == "asha"


def test_del1_second_claim_is_refused() -> None:
    """An already-claimed question refuses a second claim; ineligible callers cannot claim."""
    book = ClarificationBook()
    book.ask(_question("conv-race", "q-1"))
    assert book.claim_private("home-1", "conv-race", "   ", eligible=_allow_asha) is False
    assert book.claim_private("home-1", "conv-race", "intruder", eligible=_allow_asha) is False
    assert book.claim_private("home-1", "conv-race", "asha", eligible=_allow_asha) is True
    assert book.claim_private("home-1", "conv-race", "mallory", eligible=lambda _: True) is False
    assert book.claim_private("home-1", "conv-race", "asha", eligible=_allow_asha) is False


def test_del2_question_survives_restart() -> None:
    """Persisted open questions and their private claim survive a ClarificationBook restart."""
    store = FakeStore()
    records = RecordsService(store, FakeClock(1000.0))
    book1 = ClarificationBook(records)
    book1.ask(_question("conv-persist", "q-1", job_id="job-p1", expires_at=1500.0))
    assert (
        book1.claim_private("home-1", "conv-persist", "asha", eligible=lambda p: p == "asha")
        is True
    )

    # Simulate process restart with a brand-new ClarificationBook on the same RecordsService.
    book2 = ClarificationBook(records)
    ch, ans = book2.deliver_question("home-1", "conv-persist", ("mic", "speaker"), 1100.0) or (
        "suspended",
        None,
    )
    assert ch == "phone"
    assert ans is not None
    assert ans.question_id == "q-1"
    assert (
        book2.claim_private("home-1", "conv-persist", "mallory", eligible=lambda _: True) is False
    )
    assert (
        book2.reply(
            ReplyInput("home-1", "conv-persist", "q-1", "Cart", 1110.0, person="ravi")
        ).status
        == "forbidden"
    )
    ok = book2.reply(ReplyInput("home-1", "conv-persist", "q-1", "Cart", 1120.0, person="asha"))
    assert ok.status == "accepted"
    assert ok.job_id == "job-p1"


def test_del2_persisted_book_returns_none_for_missing_conversation() -> None:
    """Loading an unknown conversation from a persisted book returns None."""
    records = RecordsService(FakeStore(), FakeClock(1000.0))
    book = ClarificationBook(records)
    assert book.deliver_question("home-1", "conv-missing", ("mic", "speaker"), 1000.0) is None


def test_del1_unclaimed_private_question_refuses_a_reply() -> None:
    """A private question that has not been claimed refuses replies from anyone."""
    book = ClarificationBook()
    book.ask(_question("conv-unclaimed", "q-u1", private=True))
    for person in ("", "asha", "ravi"):
        res = book.reply(
            ReplyInput("home-1", "conv-unclaimed", "q-u1", "Cart", 1050.0, person=person)
        )
        assert res.status == "forbidden"
        assert res.job_id == ""


def test_rec4_erase_forgets_open_questions() -> None:
    """Forgetting an erased home drops cached questions so later replies return unknown."""
    store = FakeStore()
    records = RecordsService(store, FakeClock(1000.0))
    book = ClarificationBook(records)
    book.ask(_question("conv-e1", "q-e1"))
    book.forget_home("home-1")
    store.erase_home("home-1", deadline_s=1.0)
    assert book.reply(ReplyInput("home-1", "conv-e1", "q-e1", "List", 1050.0)).status == "unknown"
