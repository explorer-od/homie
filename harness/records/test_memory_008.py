"""Tests for 008/T02: recent talk, facts isolation, idle expiry, and durable R9 export grants."""

from typing import Literal, cast

import pytest

from contracts.generated.homie_fact_1 import Fact
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError
from harness.ports.storage import FakeStore, PutIfRequest
from harness.records.export_grants import ExportGrantStore, StoredExportGrant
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
) -> tuple[MemoryStore, ExportGrantStore, FakeStore, FakeClock]:
    disk = store or FakeStore()
    clock = FakeClock(now)
    records = RecordsService(disk, clock)
    return MemoryStore(records, clock), ExportGrantStore(records), disk, clock


def test_rec_008_recent_talk_off_10m_1d_purge_and_idle_expiry() -> None:
    """008 R1/R2: 10m in-memory, 1d encrypted, immediate purge on shrink, and idle >24h expiry."""
    mem, _grants, disk, clock = _make()
    assert mem.retention(HOME_A, "p-kitchen") == "10m"

    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Add shampoo", 1_700_000_000))
    assert [t.text for t in mem.recent_talk(HOME_A, "p-kitchen", "shared")] == ["Add shampoo"]
    assert mem.recent_talk(HOME_B, "p-kitchen", "shared") == []
    restarted, _, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0))
    assert restarted.recent_talk(HOME_A, "p-kitchen", "shared") == []

    clock.advance(660.0)
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []

    mem.set_retention(HOME_A, "p-kitchen", "1d")
    t_now = int(clock.now(deadline_s=1.0))
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Add milk", t_now))
    restarted_1d, _, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0) + 3600.0)
    assert restarted_1d.retention(HOME_A, "p-kitchen") == "1d"
    assert [t.text for t in restarted_1d.recent_talk(HOME_A, "p-kitchen", "shared")] == ["Add milk"]

    mem.set_retention(HOME_A, "p-kitchen", "10m")
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []
    restarted_shrink, _, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0))
    assert restarted_shrink.recent_talk(HOME_A, "p-kitchen", "shared") == []

    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Temp", t_now))
    mem.set_retention(HOME_A, "p-kitchen", "off")
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Ignored", t_now))
    assert mem.recent_talk(HOME_A, "p-kitchen", "shared") == []

    # Idle expiry (R2): advance >24h WITHOUT reading p-idle, then inspect raw store directly.
    mem.set_retention(HOME_A, "p-idle", "1d")
    mem.set_retention(HOME_A, "p-live", "1d")
    mem.append_talk(HOME_A, "p-idle", "shared", TalkTurn("user", "Old idle", t_now))
    mem.append_talk(HOME_A, "p-live", "shared", TalkTurn("user", "Old live", t_now))
    clock.advance(40_000.0)
    mem.append_talk(HOME_A, "p-live", "shared", TalkTurn("user", "Fresh live", t_now + 40_000))
    clock.advance(50_000.0)
    assert mem.purge_expired(HOME_A) == 1
    assert disk.get_kv(HOME_A, "recent_talk", "p-idle|shared", deadline_s=1.0) is None
    assert [t.text for t in mem.recent_talk(HOME_A, "p-live", "shared")] == ["Fresh live"]
    assert mem.purge_expired(HOME_A) == 0

    with pytest.raises(ValueError, match="retention"):
        mem.set_retention(HOME_A, "p-kitchen", cast("RetentionMode", "7d"))


def _fact(fid: str, scope: str, owners: list[str], text: str, *, patch: str = "p-kitchen") -> Fact:
    return Fact.model_validate(
        {
            "format": "homie.fact/1",
            "fact_id": fid,
            "owner_scope": scope,
            "owners": owners,
            "text": text,
            "created_at": 1_700_000_000,
            "source_patch_id": patch,
        }
    )


def test_rec_008_phone_vs_patch_fact_isolation_same_home_two_patches_and_delete() -> None:
    """008 R4/R5/R6: phone view vs patch context, same-home two-patch isolation, single owner."""
    mem, _grants, disk, clock = _make()
    with pytest.raises(ValueError, match="exactly one owner"):
        mem.save_fact(HOME_A, _fact("f-bad", "personal", ["asha", "ravi"], "Invalid multi"))

    mem.save_fact(HOME_A, _fact("f-pers", "personal", ["asha"], "Asha prefers oat milk"))
    mem.save_fact(HOME_A, _fact("f-k-asha", "shared", ["asha"], "Kitchen buys 1L shampoo"))
    mem.save_fact(HOME_A, _fact("f-k-both", "shared", ["asha", "ravi"], "Kitchen milk is organic"))

    # Phone view: Ravi sees ONLY facts he owns (NOT f-k-asha and NOT f-pers).
    assert mem.facts_for_person(HOME_A, "") == []
    assert {f.fact_id for f in mem.facts_for_person(HOME_A, "ravi")} == {"f-k-both"}
    assert {f.fact_id for f in mem.facts_for_person(HOME_A, "asha")} == {
        "f-pers",
        "f-k-asha",
        "f-k-both",
    }
    assert mem.facts_for_person(HOME_B, "asha") == []

    # Same-home two-patch isolation: unclaimed p-hall gets NONE of p-kitchen's shared facts.
    assert mem.facts_for_patch(HOME_A, "p-hall", patch_owners=["asha", "ravi"]) == []
    assert [
        f.fact_id for f in mem.facts_for_patch(HOME_A, "p-kitchen", patch_owners=["asha", "ravi"])
    ] == ["f-k-both"]
    assert {
        f.fact_id
        for f in mem.facts_for_patch(
            HOME_A, "p-kitchen", patch_owners=["asha", "ravi"], verified_person="asha"
        )
    } == {"f-pers", "f-k-asha", "f-k-both"}
    assert [
        f.fact_id
        for f in mem.facts_for_patch(
            HOME_A, "p-kitchen", patch_owners=["asha", "ravi"], verified_person="ravi"
        )
    ] == ["f-k-both"]

    assert not mem.delete_fact(HOME_A, "f-pers", actor="ravi", is_admin=True)
    assert not mem.delete_fact(HOME_A, "f-missing", actor="asha", is_admin=True)
    assert mem.delete_fact(HOME_A, "f-pers", actor="asha")
    restarted, _, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0))
    assert "f-pers" not in {f.fact_id for f in restarted.facts_for_person(HOME_A, "asha")}


def test_rec_008_caps_partial_expiry_multi_patch_and_full_home_erase() -> None:
    """008 R2/R6: 200-fact cap, partial expiry, forget_home clears retention too."""
    mem, _grants, disk, clock = _make()
    now = int(clock.now(deadline_s=1.0))
    mem.set_retention(HOME_A, "p-kitchen", "1d")
    mem.set_retention(HOME_A, "p-hall", "1d")
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "Old kitchen", now))
    mem.append_talk(HOME_A, "p-hall", "shared", TalkTurn("user", "Hall talk", now))
    clock.advance(40_000.0)
    mem.append_talk(HOME_A, "p-kitchen", "shared", TalkTurn("user", "New kitchen", now + 40_000))
    clock.advance(50_000.0)
    assert [t.text for t in mem.recent_talk(HOME_A, "p-kitchen", "shared")] == ["New kitchen"]
    assert mem.recent_talk(HOME_A, "p-hall", "shared") == []
    mem.set_retention(HOME_A, "p-kitchen", "off")
    mem.set_retention(HOME_A, "p-bath", "10m")
    mem.append_talk(HOME_A, "p-bath", "shared", TalkTurn("user", "In-mem", now + 90_000))

    for idx in range(MAX_FACTS_PER_HOME):
        mem.save_fact(HOME_A, _fact(f"f-{idx}", "shared", ["asha"], "x" * MAX_FACT_CHARS))
    mem.save_fact(HOME_A, _fact("f-0", "shared", ["asha"], "updated"))
    with pytest.raises(MemoryLimitError):
        mem.save_fact(HOME_A, _fact("f-over", "shared", ["asha"], "too many"))
    disk.put_kv(HOME_A, "facts", "_index", '["f-0", "f-dangling"]', deadline_s=1.0)
    assert [f.fact_id for f in mem.facts_for_person(HOME_A, "asha")] == ["f-0"]

    mem.forget_home(HOME_A)
    assert mem.retention(HOME_A, "p-kitchen") == "10m"
    assert mem.recent_talk(HOME_A, "p-bath", "shared") == []
    assert mem.facts_for_person(HOME_A, "asha") == []


def test_rec_008_durable_export_grants_and_provider_a_b_a_invalidation_across_restart() -> None:
    """008 R9: durable export grants revoke permanently on A -> B -> A across restart."""
    _mem, grants, disk, clock = _make()
    now = int(clock.now(deadline_s=1.0))
    assert grants.record_provider(HOME_A, "gemini") == 0
    g1 = StoredExportGrant(
        grant_id="eg-1",
        home_id=HOME_A,
        data_class="facts",
        owner_scope="shared",
        owner="shared",
        provider_receiver="gemini",
        granted_by="admin",
        granted_at=now,
        ends_at=0,
    )
    g2 = StoredExportGrant(
        grant_id="eg-2",
        home_id=HOME_A,
        data_class="recent_talk",
        owner_scope="personal",
        owner="asha",
        provider_receiver="gemini",
        granted_by="asha",
        granted_at=now,
        ends_at=0,
        stopped=True,
    )
    grants.save_grant(g1)
    grants.save_grant(g1)  # idempotent update
    grants.save_grant(g2)
    assert grants.record_provider(HOME_A, "gemini") == 0
    assert not grants.revoke_grant(HOME_A, "eg-missing")

    # Provider switch A -> B permanently revokes active grants; switching B -> A stays revoked.
    assert grants.record_provider(HOME_A, "openai") == 1
    _, restarted_grants, _, _ = _make(store=disk, now=clock.now(deadline_s=1.0))
    assert restarted_grants.record_provider(HOME_A, "gemini") == 0
    stored = {g.grant_id: g for g in restarted_grants.list_grants(HOME_A)}
    assert stored["eg-1"].stopped is True
    assert stored["eg-2"].stopped is True

    disk.put_kv(HOME_A, "memory_export_grants", "_index", '["eg-1", "eg-gone"]', deadline_s=1.0)
    assert [g.grant_id for g in restarted_grants.list_grants(HOME_A)] == ["eg-1"]
    # Replaying/resaving an already-revoked grant_id NEVER un-stops it.
    restarted_grants.save_grant(g1)
    assert restarted_grants.list_grants(HOME_A)[0].stopped is True
    restarted_grants.forget_home(HOME_A)
    assert restarted_grants.list_grants(HOME_A) == []


def test_rec_008_interrupted_provider_switch_completes_revocation_on_retry() -> None:
    """008 R9: crashing mid-provider-switch still revokes every old grant on retry."""
    fail_on_second = False
    writes = 0

    class _FlakyStore(FakeStore):
        def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
            nonlocal writes
            if fail_on_second and request.namespace == "memory_export_grants":
                writes += 1
                if writes > 1:
                    raise OSError("interrupted mid-switch")
            return super().put_kv_if(home_id, request, deadline_s=deadline_s)

    disk = _FlakyStore()
    clock = FakeClock(1_700_000_000.0)
    grants = ExportGrantStore(RecordsService(disk, clock))
    grants.record_provider(HOME_A, "gemini")
    for gid in ("eg-a", "eg-b"):
        grants.save_grant(
            StoredExportGrant(gid, HOME_A, "facts", "shared", "shared", "gemini", "admin", 10, 0)
        )
    fail_on_second = True
    with pytest.raises(OSError, match="interrupted"):
        grants.record_provider(HOME_A, "openai")
    fail_on_second = False
    # Retry completes revocation of the remaining unstopped grant before updating provider.
    assert grants.record_provider(HOME_A, "openai") == 1
    assert all(g.stopped for g in grants.list_grants(HOME_A))


def test_rec_008_overlapping_save_never_undoes_revocation_and_retries_bound() -> None:
    """008 R9: concurrent revoke between save's read and write always wins via put_kv_if."""
    interleave = False
    always_conflict = False

    class _RaceStore(FakeStore):
        def put_kv_if(self, home_id: str, request: PutIfRequest, *, deadline_s: float) -> bool:
            nonlocal interleave
            if always_conflict and request.namespace == "memory_export_grants":
                return False
            if interleave and request.namespace == "memory_export_grants":
                interleave = False
                grants.revoke_grant(home_id, request.key)
            return super().put_kv_if(home_id, request, deadline_s=deadline_s)

    disk = _RaceStore()
    grants = ExportGrantStore(RecordsService(disk, FakeClock(1_700_000_000.0)))
    g1 = StoredExportGrant("eg-race", HOME_A, "facts", "shared", "shared", "gemini", "admin", 10, 0)
    grants.save_grant(g1)
    # Trigger a concurrent revocation right before save_grant writes its conditional update.
    interleave = True
    grants.save_grant(g1)
    assert grants.list_grants(HOME_A)[0].stopped is True

    # Persistent contention exhausts retries cleanly with StorageError on both save and revoke.
    g2 = StoredExportGrant("eg-live", HOME_A, "facts", "shared", "shared", "gemini", "admin", 10, 0)
    grants.save_grant(g2)
    always_conflict = True
    with pytest.raises(StorageError):
        grants.save_grant(g2)
    with pytest.raises(StorageError):
        grants.revoke_grant(HOME_A, "eg-live")


def test_rec_008_interrupted_retention_downgrade_never_resurrects_old_talk() -> None:
    """008 R2: interrupted 1d -> 10m purge fails closed and never resurrects talk on retry or 1d."""
    fail_delete = False

    class _FlakyDeleteStore(FakeStore):
        def delete_kv(self, home_id: str, namespace: str, key: str, *, deadline_s: float) -> bool:
            if fail_delete and namespace == "recent_talk":
                raise StorageError("interrupted delete")
            return super().delete_kv(home_id, namespace, key, deadline_s=deadline_s)

    disk = _FlakyDeleteStore()
    clock = FakeClock(1_700_000_000.0)
    mem = MemoryStore(RecordsService(disk, clock), clock)
    mem.set_retention(HOME_A, "kitchen", "1d")
    mem.append_talk(HOME_A, "kitchen", "shared", TalkTurn("user", "secret oat milk", 1_700_000_000))

    fail_delete = True
    with pytest.raises(StorageError):
        mem.set_retention(HOME_A, "kitchen", "10m")
    fail_delete = False
    # Fail closed immediately under 10m; retrying 10m deletes the leftover row.
    assert mem.recent_talk(HOME_A, "kitchen", "shared") == []
    mem.set_retention(HOME_A, "kitchen", "10m")
    mem.set_retention(HOME_A, "kitchen", "1d")
    assert mem.recent_talk(HOME_A, "kitchen", "shared") == []

    # Even without retrying 10m, switching directly back to 1d purges stale on-disk talk first.
    mem.append_talk(HOME_A, "kitchen", "shared", TalkTurn("user", "second secret", 1_700_000_001))
    fail_delete = True
    with pytest.raises(StorageError):
        mem.set_retention(HOME_A, "kitchen", "10m")
    fail_delete = False
    mem.set_retention(HOME_A, "kitchen", "1d")
    assert mem.recent_talk(HOME_A, "kitchen", "shared") == []


def test_rec_008_inflight_append_cannot_write_after_switch_to_off() -> None:
    """008 R2: an append that read 1d before retention switched off never writes talk to disk."""
    disk = FakeStore()
    clock = FakeClock(1_700_000_000.0)
    records = RecordsService(disk, clock)
    switch_now = False

    class _RacingMemory(MemoryStore):
        def retention(self, home_id: str, patch_id: str) -> Literal["off", "10m", "1d"]:
            nonlocal switch_now
            mode = super().retention(home_id, patch_id)
            if switch_now:
                switch_now = False
                self.set_retention(home_id, patch_id, "off")
            return mode

    mem = _RacingMemory(records, clock)
    mem.set_retention(HOME_A, "kitchen", "1d")
    switch_now = True
    mem.append_talk(HOME_A, "kitchen", "shared", TalkTurn("user", "secret turn", 1_700_000_000))
    assert mem.retention(HOME_A, "kitchen") == "off"
    assert disk.get_kv(HOME_A, "recent_talk", "kitchen|shared", deadline_s=1.0) is None


@pytest.mark.parametrize("call_name", ["recent_talk", "purge_expired"])
def test_rec_008_inflight_read_and_purge_cannot_rewrite_after_switch_to_off(
    call_name: str,
) -> None:
    """008 R2: recent_talk and purge_expired never rewrite pruned talk after switching off."""
    switch_on_read = False

    class _RacingReadStore(FakeStore):
        def get_kv(
            self, home_id: str, namespace: str, key: str, *, deadline_s: float
        ) -> str | None:
            nonlocal switch_on_read
            val = super().get_kv(home_id, namespace, key, deadline_s=deadline_s)
            if switch_on_read and namespace == "recent_talk" and key == "kitchen|shared":
                switch_on_read = False
                mem.set_retention(home_id, "kitchen", "off")
            return val

    disk = _RacingReadStore()
    clock = FakeClock(1_700_000_000.0)
    mem = MemoryStore(RecordsService(disk, clock), clock)
    mem.set_retention(HOME_A, "kitchen", "1d")
    mem.append_talk(HOME_A, "kitchen", "shared", TalkTurn("user", "old", 1_700_000_000))
    mem.append_talk(HOME_A, "kitchen", "shared", TalkTurn("user", "newer", 1_700_000_010))
    clock.advance(86_405.0)

    switch_on_read = True
    if call_name == "recent_talk":
        assert mem.recent_talk(HOME_A, "kitchen", "shared") == []
    else:
        mem.purge_expired(HOME_A)
    assert mem.retention(HOME_A, "kitchen") == "off"
    assert disk.get_kv(HOME_A, "recent_talk", "kitchen|shared", deadline_s=1.0) is None
