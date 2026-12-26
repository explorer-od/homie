"""All four stand-in patches in one window, so one person can try a whole home (TST-1)."""

from collections.abc import Iterable, Sequence
from typing import TextIO


async def run_house_async(argv: Sequence[str], *, lines: Iterable[str], out: TextIO) -> None:
    """Pair the four stand-ins and send each typed line from the patch it names."""
    raise NotImplementedError("not implemented")
