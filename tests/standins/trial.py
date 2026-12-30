"""A pretend patch and approving phone in one window, to try the engine by hand (TST-1).

Type words as at the patch. When a yes is awaited, what the phone shows appears here.
"""

import argparse
import asyncio
import json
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


def _shown(words: str) -> str:
    """Line breaks are written out, so a value cannot draw lines of its own."""
    return "\\n".join(words.splitlines())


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
        self.out.write(f"{text}\n")
        self.out.flush()

    def _socket(self, who: StandInPatch) -> Any:
        headers = {"Authorization": f"Bearer {who.token}"}
        return self.session.ws_connect(f"{self.url.rstrip('/')}/ws", headers=headers)

    async def waiting(self) -> list[Approval]:
        """Ask the server what the phone should show."""
        found: list[Approval] = []
        async with self._socket(self.phone) as socket:
            await socket.send_str(self.phone.build_hello().model_dump_json())
            await socket.send_str(END_MARK)
            while True:
                raw = await socket.receive_str()
                # Read the format itself: what waits may hold any words.
                fmt = json.loads(raw).get("format")
                if fmt == "homie.answer/1":
                    return found
                if fmt == "homie.approval/1":
                    found.append(Approval.model_validate_json(raw))

    async def answer(self, approval: Approval, *, yes: bool) -> Answer:
        """Send the phone's yes or no and return what comes back."""
        decided = approval.model_copy(update={"decision": "yes" if yes else "no"})
        async with self._socket(self.phone) as socket:
            await socket.send_str(decided.model_dump_json())
            return Answer.model_validate_json(await socket.receive_str())

    async def approve_all(self) -> None:
        """Show each thing that waits and take a yes or no for it, and what follows from that."""
        asked = await self.waiting()
        if not asked:
            self.say("phone: nothing is waiting.")
        more = False
        for approval in asked:
            undo = "can be undone" if approval.undoable else "cannot be undone"
            self.say(f"phone: {_shown(approval.title)}")
            self.say(f"phone:   sends exactly: {_shown(approval.details)}")
            receiver = _shown(approval.receiver or "receiver not stated")
            self.say(f"phone:   to: {receiver}; {undo}")
            self.say("phone: yes or no? (anything else leaves it waiting)")
            typed = self.read().strip().lower()
            if typed in ("yes", "no"):
                answer = await self.answer(approval, yes=typed == "yes")
                self.say(f"phone: {present_answer(answer, ['screen'])}")
                more = more or bool(answer.waiting)
        if more:
            await self.approve_all()
        # This patch has been running all along, so it knows whether anything is on its way.
        if self.patch.awaiting or self.patch.later:
            for later in await self.patch.collect(self.url, session=self.session):
                self.say(f"kitchen: {present_answer(later, self.patch.working_parts)}")

    async def ask(self, words: str, language: Language) -> None:
        """Say something at the patch, and show the phone if a yes is awaited."""
        self.patch.language = language
        self.patch.hold_talk()
        try:
            answer = await self.patch.send_over_ws(
                self.url, f"trial-{secrets.token_hex(6)}", words, session=self.session
            )
        finally:
            self.patch.release_talk()
        self.say(f"kitchen: {present_answer(answer, self.patch.working_parts)}")
        if answer.waiting:
            await self.approve_all()

    async def line(self, typed: str) -> None:
        """Do what one typed line asks."""
        if typed == "waiting":
            await self.approve_all()
            return
        first, _, rest = typed.partition(" ")
        language: Language = "en"
        words = typed
        for known in LANGUAGES:
            # "hi homie ..." is a greeting: Hindi only when what follows is not plain English.
            greeting = known == "hi" and rest.isascii()
            if first == known and rest.strip() and not greeting:
                language, words = known, rest.strip()
        await self.ask(words, language)


async def run_trial_async(argv: Sequence[str], *, read: ReadLine, out: TextIO) -> None:
    """Pair both and take lines until there are no more."""
    parser = argparse.ArgumentParser(prog="homie-trial")
    parser.add_argument("--url", required=True)
    parser.add_argument("--code", required=True, help="the patch's pairing code")
    parser.add_argument("--approver-code", required=True, help="the phone's pairing code")
    args = parser.parse_args(list(argv))
    async with aiohttp.ClientSession() as session:
        patch, phone = StandInPatch("kitchen"), StandInPatch("fridge", label="phone")
        try:
            await patch.pair_http(str(args.url), str(args.code), session=session)
            await phone.pair_http(str(args.url), str(args.approver_code), session=session)
        except (aiohttp.ClientError, TypeError, ValueError):
            out.write("No answer. Is the server running?\n")
            return
        window = Window(str(args.url), patch, phone, session, read, out)
        window.say(NOTICE.rstrip())
        while typed := read():
            if typed.strip() == "stop":
                return
            if not typed.strip():
                continue
            try:
                await window.line(typed.strip())
            except (aiohttp.ClientError, TypeError, ValueError):
                window.say("No answer. Is the server running?")


def run_trial_cli(argv: Sequence[str]) -> None:
    """Command line entry point for `python -m tests.standins.trial`."""
    asyncio.run(run_trial_async(argv, read=sys.stdin.readline, out=sys.stdout))


if __name__ == "__main__":
    run_trial_cli(sys.argv[1:])
