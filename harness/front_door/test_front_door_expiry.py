"""Tests for harness/front_door: a pairing code at the edge of its lifetime (DOR-4)."""

import pytest

from contracts.generated.homie_pair_1 import Pair
from harness.front_door.door import FrontDoor, UnauthorizedError
from harness.ports.clock import FakeClock
from harness.ports.storage import FakeStore
from harness.records.service import RecordsService

CODE_LIFETIME_S = 300.0
JUST_UNDER_S = 0.5
JUST_OVER_S = 0.5
BETA_ISSUED_LATER_S = 10.0


def _pair(door: FrontDoor, code: str, label: str, source: str) -> str:
    msg = Pair(format="homie.pair/1", code=code, label=label, parts=["mic"])
    return door.pair(msg, source=source).home_id


def test_dor4_a_code_is_refused_at_and_after_the_moment_it_runs_out() -> None:
    clock = FakeClock(1000.0)
    door = FrontDoor(RecordsService(FakeStore(), clock), clock, code_ttl_s=CODE_LIFETIME_S)
    code_before = door.issue_code("home-alpha")
    code_at = door.issue_code("home-alpha")
    code_after = door.issue_code("home-alpha")
    clock.advance(BETA_ISSUED_LATER_S)
    code_beta = door.issue_code("home-beta")

    # Immediately before the boundary the code still works.
    clock.advance(CODE_LIFETIME_S - BETA_ISSUED_LATER_S - JUST_UNDER_S)
    assert _pair(door, code_before, "p-before", "s-before") == "home-alpha"

    # Exactly the configured lifetime after issue, the code has run out.
    clock.advance(JUST_UNDER_S)
    with pytest.raises(UnauthorizedError):
        _pair(door, code_at, "p-at", "s-at")

    # Beyond the boundary it stays refused.
    clock.advance(JUST_OVER_S)
    with pytest.raises(UnauthorizedError):
        _pair(door, code_after, "p-after", "s-after")

    # Another home's code, issued later, is unaffected by the first home's codes running out.
    assert _pair(door, code_beta, "p-beta", "s-beta") == "home-beta"
