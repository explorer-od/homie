"""Tests for harness/front_door (DOR-1 through DOR-5)."""

import pytest

from contracts.generated.homie_pair_1 import Pair
from harness.front_door.door import (
    FrontDoor,
    FrontDoorUnavailableError,
    RateLimitedError,
    UnauthorizedError,
)
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService

CODE_EXPIRED_S = 301.0
LOCKOUT_CLEAR_S = 61.0
MIN_TOKEN_LEN = 24
MAX_TRACKED = 2


def _setup() -> tuple[FrontDoor, FakeClock, FakeStore, RecordsService]:
    store = FakeStore()
    clock = FakeClock(1000.0)
    records = RecordsService(store, clock)
    door = FrontDoor(records, clock)
    return door, clock, store, records


def test_dor1_key_alone_decides_home_across_two_homes() -> None:
    door, _, _, _ = _setup()
    code_a = door.issue_code("home-alpha")
    code_b = door.issue_code("home-beta")
    res_a = door.pair(Pair(format="homie.pair/1", code=code_a, label="home-beta", parts=["mic"]))
    res_b = door.pair(Pair(format="homie.pair/1", code=code_b, label="home-alpha", parts=["light"]))

    # Even when a patch label names the other home, the key alone decides the home.
    caller_a = door.verify(res_a.token)
    caller_b = door.verify(res_b.token)
    assert caller_a.home_id == "home-alpha"
    assert caller_b.home_id == "home-beta"
    updated = door.update_parts(caller_a, ["mic", "light"])
    assert updated.parts == ("mic", "light")


def test_dor2_wrong_key_and_unknown_home_get_same_answer() -> None:
    door, _, _, _ = _setup()
    code = door.issue_code("home-alpha")
    door.pair(Pair(format="homie.pair/1", code=code, label="p1", parts=["mic"]))

    with pytest.raises(UnauthorizedError) as err_wrong:
        door.verify("wrong-token-for-known-home", source="s1")
    with pytest.raises(UnauthorizedError) as err_unknown:
        door.verify("token-for-nonexistent-home", source="s2")
    assert str(err_wrong.value) == str(err_unknown.value) == "unauthorized"


def test_dor3_removed_patch_is_refused_immediately() -> None:
    door, _, store, _ = _setup()
    code = door.issue_code("home-alpha")
    res = door.pair(Pair(format="homie.pair/1", code=code, label="p1", parts=["mic"]))
    assert door.verify(res.token).patch_id == res.patch_id
    assert door.remove("home-alpha", res.patch_id)
    assert not door.remove("home-alpha", res.patch_id)
    with pytest.raises(UnauthorizedError):
        door.verify(res.token)

    # Unreadable key store refuses everyone cleanly.
    code2 = door.issue_code("home-alpha")
    res2 = door.pair(Pair(format="homie.pair/1", code=code2, label="p2", parts=["mic"]))
    store.fail_timeout = True
    with pytest.raises(FrontDoorUnavailableError):
        door.verify(res2.token)


def test_dor4_a_code_works_once_and_runs_out() -> None:
    door, clock, _, _ = _setup()
    code_once = door.issue_code("home-alpha")
    first = door.pair(Pair(format="homie.pair/1", code=code_once, label="p1", parts=["mic"]))
    assert first.home_id == "home-alpha"
    # Second use of the same code fails.
    with pytest.raises(UnauthorizedError):
        door.pair(Pair(format="homie.pair/1", code=code_once, label="p2", parts=["mic"]))

    # Expired code fails.
    code_late = door.issue_code("home-beta")
    clock.advance(CODE_EXPIRED_S)
    with pytest.raises(UnauthorizedError):
        door.pair(Pair(format="homie.pair/1", code=code_late, label="p3", parts=["mic"]))


def test_dor5_repeated_wrong_tries_slow_down_only_that_source() -> None:
    door, clock, _, _ = _setup()
    code_b = door.issue_code("home-beta")
    res_b = door.pair(Pair(format="homie.pair/1", code=code_b, label="p-b", parts=["mic"]))

    for _ in range(3):
        with pytest.raises(UnauthorizedError):
            door.verify("bad-key", source="flood-source")
    with pytest.raises(RateLimitedError):
        door.verify("bad-key", source="flood-source")

    # Another home / source is completely unaffected.
    assert door.verify(res_b.token, source="other-source").home_id == "home-beta"

    # After lockout expires, the source can try again.
    clock.advance(LOCKOUT_CLEAR_S)
    assert door.verify(res_b.token, source="flood-source").home_id == "home-beta"


def test_dor1_paired_patches_survive_restart_and_never_store_raw_token() -> None:
    door, clock, _, records = _setup()
    code_a = door.issue_code("home-alpha")
    code_b = door.issue_code("home-beta")
    res_a = door.pair(Pair(format="homie.pair/1", code=code_a, label="p-a", parts=["mic"]))
    res_b = door.pair(Pair(format="homie.pair/1", code=code_b, label="p-b", parts=["light"]))

    # Raw tokens must never be stored in records; only digests are stored.
    raw_a = records.get_kv("home-alpha", "patches", res_a.patch_id)
    assert raw_a is not None
    assert res_a.token not in raw_a
    assert len(res_a.token) >= MIN_TOKEN_LEN

    caller_a = door.verify(res_a.token)
    door.update_parts(caller_a, ["mic", "light"])

    # Brand-new FrontDoor instance (restart) must recognize both homes and updated parts.
    restarted = FrontDoor(records, clock)
    verified_a = restarted.verify(res_a.token)
    verified_b = restarted.verify(res_b.token)
    assert verified_a.home_id == "home-alpha"
    assert verified_a.parts == ("mic", "light")
    assert verified_b.home_id == "home-beta"
    assert verified_b.parts == ("light",)


def test_dor3_removed_patch_cannot_update_parts_across_two_homes() -> None:
    door, _, _, _ = _setup()
    res_a = door.pair(
        Pair(format="homie.pair/1", code=door.issue_code("home-alpha"), label="a", parts=["mic"])
    )
    res_b = door.pair(
        Pair(format="homie.pair/1", code=door.issue_code("home-beta"), label="b", parts=["mic"])
    )
    caller_a = door.verify(res_a.token)
    assert door.remove("home-alpha", res_a.patch_id)
    with pytest.raises(UnauthorizedError):
        door.update_parts(caller_a, ["mic", "light"])
    with pytest.raises(UnauthorizedError):
        door.verify(res_a.token)
    assert door.verify(res_b.token).home_id == "home-beta"


def test_dor4_pair_rate_limit_and_full_disk_preserves_code() -> None:
    door, _, store, _ = _setup()
    for _ in range(3):
        with pytest.raises(UnauthorizedError):
            door.pair(
                Pair(format="homie.pair/1", code="PAIR-00000000", label="x", parts=["mic"]),
                source="guess-ip",
            )
    with pytest.raises(RateLimitedError):
        door.pair(
            Pair(format="homie.pair/1", code="PAIR-00000001", label="x", parts=["mic"]),
            source="guess-ip",
        )

    code = door.issue_code("home-alpha")
    store.fail_full = True
    with pytest.raises(FrontDoorUnavailableError):
        door.pair(Pair(format="homie.pair/1", code=code, label="p1", parts=["mic"]))
    store.fail_full = False
    # Code was NOT consumed on failed save, so retry succeeds.
    paired = door.pair(Pair(format="homie.pair/1", code=code, label="p1", parts=["mic"]))
    assert paired.home_id == "home-alpha"


def test_dor5_valid_key_not_blocked_by_same_source_failures_and_bounded_sources() -> None:
    store = FakeStore()
    clock = FakeClock(1000.0)
    records = RecordsService(store, clock)
    door = FrontDoor(records, clock)
    door.max_tracked_sources = MAX_TRACKED
    res_b = door.pair(
        Pair(format="homie.pair/1", code=door.issue_code("home-beta"), label="b", parts=["mic"])
    )

    for _ in range(3):
        with pytest.raises(UnauthorizedError):
            door.verify("bad-key", source="shared-proxy")
    with pytest.raises(RateLimitedError):
        door.verify("bad-key", source="shared-proxy")

    # A valid key from the SAME shared proxy must still succeed (DOR-5).
    assert door.verify(res_b.token, source="shared-proxy").home_id == "home-beta"

    # Tracking table prunes expired lockouts and stays bounded under distinct sources.
    for _ in range(3):
        with pytest.raises(UnauthorizedError):
            door.verify("bad-key", source="stale-attacker")
    clock.advance(LOCKOUT_CLEAR_S)
    for idx in range(5):
        with pytest.raises(UnauthorizedError):
            door.verify("bad-key", source=f"attacker-{idx}")
    assert len(door.tracked_sources()) <= MAX_TRACKED

    # If a patch record is deleted directly without clearing token_index, verify still refuses.
    records.delete_kv("home-beta", "patches", res_b.patch_id)
    with pytest.raises(UnauthorizedError):
        door.verify(res_b.token, source="orphan-check")
