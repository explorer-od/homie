"""Shared contract tests run against every port fake and real adapter (PRT-1)."""

from collections.abc import Callable

from harness.ports.clock import ClockPort
from harness.ports.patch_link import PatchLinkPort
from harness.ports.storage import StorePort


def run_store_contract_tests(make_store: Callable[[], StorePort]) -> None:
    """Verify multi-home storage, dedupe, undo, KV, and audit logs."""
    raise NotImplementedError


def run_clock_contract_tests(make_clock: Callable[[], ClockPort]) -> None:
    """Verify monotonic clock reads and deadline enforcement."""
    raise NotImplementedError


def run_patch_link_contract_tests(
    make_link: Callable[[], tuple[PatchLinkPort, Callable[[str], None], Callable[[str], None]]],
) -> None:
    """Verify patch delivery and offline handling."""
    raise NotImplementedError
