"""A pretend patch and approving phone in one window, to try the engine by hand (TST-1).

Type words as at the patch. When a yes is awaited, what the phone shows appears here.
"""

import argparse
import asyncio
import secrets
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any, TextIO

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from tests.standins.patch import LANGUAGES, Language, StandInPatch, present_answer

NOTICE = (
    "This is a trial. Everything you type here goes to Google.\n"
    "Type invented words only. Start a line with mr or hi for Marathi or Hindi.\n"
    "Type 'waiting' to see what waits for a yes, or 'stop' to leave.\n"
)
# Sent after a hello: its failure answer marks the end of what the server had to show.
END_MARK = "{}"

ReadLine = Callable[[], str]


@dataclass
class Window:
    """The patch, the phone and where their words go."""

    url: str
    patch: StandInPatch
    phone: StandInPatch
    session: aiohttp.ClientSession
    read: ReadLine
    out: TextIO

    def say(self, text: str) -> None:
        """Show a line at once."""
        raise NotImplementedError

    def _socket(self, who: StandInPatch) -> Any:
        raise NotImplementedError

    async def waiting(self) -> list[Approval]:
        """Ask the server what the phone should show."""
        raise NotImplementedError

    async def answer(self, approval: Approval, *, yes: bool) -> Answer:
        """Send the phone's yes or no and return what comes back."""
        raise NotImplementedError

    async def approve_all(self) -> None:
        """Show each thing that waits and take a yes or no for it."""
        raise NotImplementedError

    async def ask(self, words: str, language: Language) -> None:
        """Say something at the patch, and show the phone if a yes is awaited."""
        raise NotImplementedError

    async def line(self, typed: str) -> None:
        """Do what one typed line asks."""
        raise NotImplementedError


async def run_trial_async(argv: Sequence[str], *, read: ReadLine, out: TextIO) -> None:
    """Pair both and take lines until there are no more."""
    raise NotImplementedError


def run_trial_cli(argv: Sequence[str]) -> None:
    """Command line entry point for `python -m tests.standins.trial`."""
    raise NotImplementedError


if __name__ == "__main__":
    run_trial_cli(sys.argv[1:])
