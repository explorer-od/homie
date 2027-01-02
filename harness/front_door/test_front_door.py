"""Tests for harness/front_door (DOR-1 through DOR-5)."""

import hashlib
import threading
import time

import pytest

from contracts.generated.homie_pair_1 import Pair
from harness.front_door.door import (
    FrontDoor,
    FrontDoorError,
    FrontDoorUnavailableError,
    PairingResult,
    RateLimitedError,
    UnauthorizedError,
)
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageFullError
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


WRONG_GUESSES = 50
AT_ONCE = 8
SLOW_SAVE_S = 0.02


def _pair_msg(code: str, label: str = "p") -> Pair:
    return Pair(format="homie.pair/1", code=code, label=label, parts=["mic"])


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _kv_lines(store: FakeStore, home_id: str) -> dict[tuple[str, str], str]:
    # Look straight at what the fake holds, as a person reading the disk would.
    held: dict[str, dict[tuple[str, str], str]] = vars(store)["_kv"]
    return held.get(home_id, {})


def _kv_count(store: FakeStore, home_id: str) -> int:
    return len(_kv_lines(store, home_id))


def _kv_mentions(store: FakeStore, home_id: str, word: str) -> bool:
    lines = _kv_lines(store, home_id)
    return any(word in key or word in value for (_space, key), value in lines.items())


def test_dor5_a_slowed_source_is_refused_even_with_the_right_code() -> None:
    door, _, _, _ = _setup()
    code = door.issue_code("home-alpha")
    for idx in range(WRONG_GUESSES):
        with pytest.raises((UnauthorizedError, RateLimitedError)):
            door.pair(_pair_msg(f"PAIR-0000{idx:04d}"), source="guesser")

    # The right code from the slowed source gets the same limited reply.
    with pytest.raises(RateLimitedError):
        door.pair(_pair_msg(code), source="guesser")
    # The same code still works from another source.
    assert door.pair(_pair_msg(code), source="neighbour").home_id == "home-alpha"


def test_dor4_eight_patches_sending_one_code_at_once_pair_only_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    door, _, _, records = _setup()
    real_put = records.put_kv

    def slow_put(home_id: str, namespace: str, key: str, value: str) -> None:
        time.sleep(SLOW_SAVE_S)
        real_put(home_id, namespace, key, value)

    monkeypatch.setattr(records, "put_kv", slow_put)
    code = door.issue_code("home-alpha")
    ready = threading.Barrier(AT_ONCE)
    paired: list[PairingResult] = []
    refused: list[FrontDoorError] = []

    def send(idx: int) -> None:
        ready.wait()
        try:
            paired.append(door.pair(_pair_msg(code, f"p{idx}"), source=f"patch-{idx}"))
        except FrontDoorError as err:
            refused.append(err)

    threads = [threading.Thread(target=send, args=(idx,)) for idx in range(AT_ONCE)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(paired) == 1
    assert len(refused) == AT_ONCE - 1
    assert all(isinstance(err, UnauthorizedError) for err in refused)


def test_dor4_a_pairing_that_fails_half_way_leaves_no_patch_and_keeps_the_code(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    door, _, store, records = _setup()
    real_put = records.put_kv

    def full_key_list(home_id: str, namespace: str, key: str, value: str) -> None:
        if home_id == "_system":
            raise StorageFullError("full")
        real_put(home_id, namespace, key, value)

    monkeypatch.setattr(records, "put_kv", full_key_list)
    code = door.issue_code("home-alpha")
    with pytest.raises(FrontDoorUnavailableError):
        door.pair(_pair_msg(code))
    # Nothing of the half-done pairing stays behind.
    assert _kv_count(store, "home-alpha") == 0
    assert _kv_count(store, "_system") == 0

    monkeypatch.setattr(records, "put_kv", real_put)
    assert door.pair(_pair_msg(code)).home_id == "home-alpha"


def test_dor2_an_erased_homes_key_gets_the_same_answer_as_an_unknown_key() -> None:
    door, _, _, _ = _setup()
    res = door.pair(_pair_msg(door.issue_code("home-alpha")))
    other = door.pair(_pair_msg(door.issue_code("home-beta")))
    door.erase_home("home-alpha")

    with pytest.raises(UnauthorizedError) as err_erased:
        door.verify(res.token, source="s1")
    with pytest.raises(UnauthorizedError) as err_unknown:
        door.verify("never-issued-key", source="s2")
    assert str(err_erased.value) == str(err_unknown.value) == "unauthorized"
    assert door.verify(other.token, source="s3").home_id == "home-beta"


def test_dor2_a_home_erased_behind_the_front_doors_back_answers_as_unknown() -> None:
    door, _, _, records = _setup()
    res = door.pair(_pair_msg(door.issue_code("home-alpha")))
    records.erase_home("home-alpha")

    with pytest.raises(FrontDoorError) as err:
        door.verify(res.token)
    assert type(err.value) is UnauthorizedError
    assert str(err.value) == "unauthorized"
    # The stale line is gone from the shared key list as well.
    assert records.get_kv("_system", "token_index", _digest(res.token)) is None


def test_rec4_erasing_a_home_leaves_no_trace_of_it_in_the_shared_key_list() -> None:
    door, _, store, records = _setup()
    first = door.pair(_pair_msg(door.issue_code("home-alpha"), label="p1"))
    second = door.pair(_pair_msg(door.issue_code("home-alpha"), label="p2"))
    removed = door.pair(_pair_msg(door.issue_code("home-alpha"), label="p3"))
    other = door.pair(_pair_msg(door.issue_code("home-beta"), label="p1"))
    assert door.remove("home-alpha", removed.patch_id)

    door.erase_home("home-alpha")
    assert records.is_erased("home-alpha")
    assert not _kv_mentions(store, "_system", "home-alpha")
    for res in (first, second):
        assert not _kv_mentions(store, "_system", _digest(res.token))
    assert _kv_mentions(store, "_system", _digest(other.token))
    assert door.verify(other.token).home_id == "home-beta"


def test_dor_the_key_is_not_in_the_printed_form_of_a_pairing_result() -> None:
    door, _, _, _ = _setup()
    res = door.pair(_pair_msg(door.issue_code("home-alpha")))
    assert res.token not in repr(res)
    assert res.token not in str(res)
