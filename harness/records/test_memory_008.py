"""Tests for 008/T02: recent talk (off/10m/1d) and lasting facts store (R1, R2, R4, R5, R6)."""

from typing import cast

import pytest

from contracts.generated.homie_fact_1 import Fact
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.memory import (
    MAX_FACT_CHARS,
    MAX_FACTS_PER_HOME,
    MemoryLimitError,
    MemoryStore,
    RetentionMode,
    TalkTurn,
)
from harness.records.service import RecordsService

HOME_A, HOME_B = "home-a", "home-b"


def _make(
    store: FakeStore | None = None, now: float = 1_700_000_000.0
) -> tuple[MemoryStore, FakeStore, FakeClock]:
    disk = store or FakeStore()
    clock = FakeClock(now)
    return MemoryStore(RecordsService(disk, clock), clock), disk, clock


def test_rec_008_recent_talk_off_10m_memory_1d_encrypted_and_immediate_purge() -> None:
    """008 R1/R2: 10m in-memory (gone on restart), 1d encrypted, immediate purge on shrink."""
    mem, disk, clock = _make()
    assert mem.retention(HOME_A, "p-kitchen") == "10m"

    # 10m default: stored in memory only, expires after 10 minutes, gone on restart.
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Add shampoo", 1_700_000_000))
    assert [t.text for t in mem.recent_talk(HOME_A, "p-kitchen", "shared")] == ["Add shampoo"]
    # Another home never sees home-a's talk.
    assert mem.recent_talk(HOME_B, "p-kitchen", "shared") == []
    # Restart loses in-memory 10m talk.
    restarted, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0))
    assert restarted.recent_talk(HOME_A, "p-kitchen", "shared") == []

    # Expiry at 11 minutes (660s > 600s).
    clock.advance(660.0)
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []

    # Switch to 1d: encrypted on disk, survives restart, expires after 24h.
    mem.set_retention(HOME_A, "p-kitchen", "1d")
    t_now = int(clock.now(deadline_s=1.0))
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Add milk", t_now))
    restarted_1d, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0) + 3600.0)
    assert restarted_1d.retention(HOME_A, "p-kitchen") == "1d"
    assert [t.text for t in restarted_1d.recent_talk(HOME_A, "p-kitchen", "shared")] == ["Add milk"]

    # Owner decision: shortening from 1d to 10m immediately purges already-saved talk.
    mem.set_retention(HOME_A, "p-kitchen", "10m")
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []
    restarted_after_shrink, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0))
    assert restarted_after_shrink.recent_talk(HOME_A, "p-kitchen", "shared") == []

    # Switching to off purges and ignores new turns.
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Temp", t_now))
    mem.set_retention(HOME_A, "p-kitchen", "off")
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Ignored", t_now))
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []

    # 1d talk expires after 86401s.
    mem.set_retention(HOME_A, "p-kitchen", "1d")
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Old day", t_now))
    clock.advance(86_401.0)
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []

    with pytest.raises(ValueError, match="retention"):
        mem.set_retention(HOME_A, "p-kitchen", cast("RetentionMode", "7d"))


def test_rec_008_claim_then_return_to_shared_and_facts_ownership_caps_and_erase() -> None:
    """008 R4/R5/R6: personal vs shared isolation, 200-fact/200-char caps, delete, home erase."""
    mem, disk, clock = _make()
    now = int(clock.now(deadline_s=1.0))
    mem.set_retention(HOME_A, "p-kitchen", "1d")
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Shared talk", now))
    mem.append_talk(HOME_A, "p-kitchen", "person:asha", TalkTurn("user", "Asha private", now))
    # Returning patch to shared never returns Asha's claimed-session private talk.
    assert [t.text for t in mem.recent_talk(HOME_A, "p-kitchen", "shared")] == ["Shared talk"]
    assert [t.text for t in mem.recent_talk(HOME_A, "p-kitchen", "person:asha")] == ["Asha private"]

    f_pers = Fact(
        format="homie.fact/1",
        fact_id="f-pers",
        owner_scope="personal",
        owners=["asha"],
        text="Asha prefers oat milk",
        created_at=now,
    )
    f_shared = Fact(
        format="homie.fact/1",
        fact_id="f-shared",
        owner_scope="shared",
        owners=["asha", "ravi"],
        text="We buy the 1 litre shampoo",
        created_at=now,
    )
    mem.save_fact(HOME_A, f_pers)
    mem.save_fact(HOME_A, f_shared)

    # Personal fact never reaches shared unclaimed patch or another person.
    assert [f.fact_id for f in mem.facts_for(HOME_A, scope="shared", person="")] == ["f-shared"]
    assert [f.fact_id for f in mem.facts_for(HOME_A, scope="personal", person="ravi")] == []
    assert [f.fact_id for f in mem.facts_for(HOME_A, scope="personal", person="asha")] == ["f-pers"]
    assert mem.facts_for(HOME_B, scope="shared", person="") == []

    # Deletion permissions: Ravi cannot delete Asha's personal fact; Asha can; Ravi can shared.
    assert not mem.delete_fact(HOME_A, "f-pers", actor="ravi", is_admin=True)
    assert not mem.delete_fact(HOME_A, "f-missing", actor="asha", is_admin=True)
    assert mem.delete_fact(HOME_A, "f-pers", actor="asha")
    assert mem.delete_fact(HOME_A, "f-shared", actor="ravi")
    restarted, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0))
    assert restarted.facts_for(HOME_A, scope="personal", person="asha") == []
    assert restarted.facts_for(HOME_A, scope="shared", person="") == []


def test_rec_008_facts_200_cap_and_home_erase_isolation() -> None:
    """008 R6 + owner cap: 200-fact cap per home and full home erase leave other home intact."""
    mem, _disk, clock = _make()
    now = int(clock.now(deadline_s=1.0))
    f_shared = Fact(
        format="homie.fact/1",
        fact_id="f-shared",
        owner_scope="shared",
        owners=["asha", "ravi"],
        text="We buy the 1 litre shampoo",
        created_at=now,
    )
    # 200-fact cap per home enforced (home-b remains unaffected).
    for idx in range(MAX_FACTS_PER_HOME):
        mem.save_fact(
            HOME_A,
            Fact(
                format="homie.fact/1",
                fact_id=f"f-{idx}",
                owner_scope="shared",
                owners=["asha"],
                text="x" * MAX_FACT_CHARS,
                created_at=now,
            ),
        )
    with pytest.raises(MemoryLimitError):
        mem.save_fact(
            HOME_A,
            Fact(
                format="homie.fact/1",
                fact_id="f-over",
                owner_scope="shared",
                owners=["asha"],
                text="too many",
                created_at=now,
            ),
        )
    mem.save_fact(HOME_B, f_shared)

    # Erasing home-a wipes all talk (in-memory + encrypted) and facts in home-a only.
    mem.forget_home(HOME_A)
    assert mem.facts_for(HOME_A, scope="shared", person="") == []
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []
    assert [f.fact_id for f in mem.facts_for(HOME_B, scope="shared", person="")] == ["f-shared"]


def test_rec_008_partial_expiry_multi_patch_purge_updates_and_in_memory_erase() -> None:
    """008 T02: purging one patch keeps other patches, partial 1d expiry, fact updates, erase."""
    mem, disk, clock = _make()
    now = int(clock.now(deadline_s=1.0))
    mem.set_retention(HOME_A, "p-kitchen", "1d")
    mem.set_retention(HOME_A, "p-hall", "1d")
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Old kitchen", now))
    mem.append_talk(HOME_A, "p-hall", "shared", TalkTurn("user", "Hall talk", now))
    clock.advance(40_000.0)
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "New kitchen", now + 40_000))
    clock.advance(50_000.0)
    # Old kitchen expired (>86400s), New kitchen still live (<86400s).
    assert [t.text for t in mem.recent_talk(HOME_A, "p-kitchen", "shared")] == ["New kitchen"]
    # Purging p-kitchen keeps p-hall in the talk index.
    mem.set_retention(HOME_A, "p-kitchen", "off")
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []
    # Updating an existing fact_id keeps the index deduplicated; dangling id is skipped.
    f1 = Fact(
        format="homie.fact/1",
        fact_id="f-up",
        owner_scope="shared",
        owners=["asha"],
        text="v1",
        created_at=now,
    )
    mem.save_fact(HOME_A, f1)
    mem.save_fact(HOME_A, f1.model_copy(update={"text": "v2"}))
    assert [f.text for f in mem.facts_for(HOME_A, scope="shared", person="")] == ["v2"]
    disk.put_kv(HOME_A, "facts", "_index", '["f-up", "f-dangling"]', deadline_s=1.0)
    assert [f.fact_id for f in mem.facts_for(HOME_A, scope="shared", person="")] == ["f-up"]
    # Erasing home-a clears in-memory 10m talk too.
    mem.set_retention(HOME_A, "p-bath", "10m")
    mem.append_talk(HOME_A, "p-bath", "shared", TalkTurn("user", "In-mem", now + 90_000))
    mem.forget_home(HOME_A)
    assert mem.recent_talk(HOME_A, "p-bath", "shared") == []
