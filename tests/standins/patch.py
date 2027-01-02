"""Stand-in patches speaking the exact wire contracts (PAT-2, R10)."""

import argparse
import asyncio
import sys
from collections.abc import Iterable, Sequence
from typing import Literal, TextIO

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

Part = Literal["mic", "speaker", "screen", "light", "button", "buzzer"]
Language = Literal["en", "mr", "hi"]
LANGUAGES: tuple[Language, ...] = ("en", "mr", "hi")
HTTP_OK = 200

PRESETS: dict[str, tuple[Part, ...]] = {
    "bathroom": ("mic", "speaker", "light"),
    "kitchen": ("mic", "speaker", "screen", "light", "button"),
    "fridge": ("mic", "screen", "light", "button"),
    "nightstand": ("mic", "speaker", "screen", "light", "buzzer"),
}


class StandInError(Exception):
    """Base error for stand-in patch actions."""


class TalkNotHeldError(StandInError):
    """Raised when sending words without holding the talk control (PAT-2)."""


class PartFailedError(StandInError):
    """Raised when a required patch part is not working."""


class DisconnectedError(StandInError):
    """Raised when a stand-in patch is disconnected."""


class StandInPatch:
    """Simulated hardware patch speaking the real message contracts."""

    def __init__(self, preset: str, *, label: str = "", language: Language = "en") -> None:
        if preset not in PRESETS:
            raise ValueError(f"unknown preset: {preset}")
        self.preset = preset
        self.label = label or preset
        self.language: Language = language
        self.patch_id = ""
        self.token = ""
        self.connected = True
        self.talk_held = False
        self.working_parts: list[Part] = list(PRESETS[preset])
        self.last_answer: Answer | None = None
        # Requests told to wait, whose real answer is still to come.
        self.awaiting: set[str] = set()
        self.sent = False
        self.later: list[Answer] = []

    def hold_talk(self) -> None:
        """Hold the talk control down so words can be sent."""
        self.talk_held = True

    def release_talk(self) -> None:
        """Let go of the talk control."""
        self.talk_held = False

    def fail_part(self, part: Part) -> None:
        """Mark the part as broken so it is no longer listed as working."""
        self.working_parts = [p for p in self.working_parts if p != part]

    def restore_part(self, part: Part) -> None:
        """Mark one of the preset's parts as working again, listed once in preset order.

        A part the preset never had is refused, so a hello never advertises it.
        """
        parts = PRESETS[self.preset]
        if part not in parts:
            raise ValueError(f"{self.preset} has no {part}")
        self.working_parts = [p for p in parts if p == part or p in self.working_parts]

    def disconnect(self) -> None:
        """Drop the connection and let go of the talk control."""
        self.connected = False
        self.release_talk()

    def reconnect(self) -> None:
        """Bring the connection back."""
        self.connected = True

    def build_pair(self, code: str) -> Pair:
        """Build the pairing message for the code with this patch's label and working parts."""
        return Pair(
            format="homie.pair/1",
            code=code,
            label=self.label,
            parts=list(self.working_parts),
        )

    def build_hello(self) -> Hello:
        """Build the hello message naming the working parts and language."""
        return Hello(
            format="homie.hello/1",
            working_parts=list(self.working_parts),
            language=self.language,
        )

    def build_request(self, request_id: str, text: str) -> Request:
        """Build a request for the words; refuse if disconnected, talk not held or mic broken."""
        if not self.connected:
            raise DisconnectedError("patch is disconnected")
        if not self.talk_held:
            raise TalkNotHeldError("talk control must be held to send words")
        if "mic" not in self.working_parts:
            raise PartFailedError("mic is not working")
        return Request(
            format="homie.request/1",
            request_id=request_id,
            text=text,
            held=True,
            language=self.language,
        )

    def receive_answer(self, answer: Answer) -> None:
        """Keep the answer as the last one received."""
        self.last_answer = answer

    async def pair_http(
        self, base_url: str, code: str, *, session: aiohttp.ClientSession
    ) -> tuple[str, str]:
        """Pair with the server over HTTP and keep the patch ID and token it returns."""
        url = f"{base_url.rstrip('/')}/pair"
        async with session.post(url, json=self.build_pair(code).model_dump()) as resp:
            if resp.status != HTTP_OK:
                raise StandInError(f"pair failed with status {resp.status}")
            body: dict[str, object] = await resp.json()
        self.patch_id = str(body["patch_id"])
        self.token = str(body["token"])
        return self.patch_id, self.token

    async def say_once(
        self, base_url: str, request_id: str, text: str, *, session: aiohttp.ClientSession
    ) -> Answer:
        """Simulate one talk gesture for a synthetic utterance."""
        self.hold_talk()
        try:
            return await self.send_over_ws(base_url, request_id, text, session=session)
        finally:
            self.release_talk()

    async def send_over_ws(
        self,
        base_url: str,
        request_id: str,
        text: str,
        *,
        session: aiohttp.ClientSession,
    ) -> Answer:
        """Send hello and one request over the socket and return the single answer."""
        ws_url = f"{base_url.rstrip('/')}/ws"
        headers = {"Authorization": f"Bearer {self.token}"}
        req = self.build_request(request_id, text)
        self.sent = True
        async with session.ws_connect(ws_url, headers=headers) as ws:
            await ws.send_str(self.build_hello().model_dump_json())
            await ws.send_str(req.model_dump_json())
            answer = Answer.model_validate_json(await ws.receive_str())
            # A patch that restarted does not know what else is coming, so only its own
            # number, or a refusal of the message, is the reply.
            while answer.request_id not in (request_id, "invalid"):
                self._arrived(answer)
                answer = Answer.model_validate_json(await ws.receive_str())
        if answer.waiting:
            self.awaiting.add(request_id)
        self.receive_answer(answer)
        return answer

    def _arrived(self, answer: Answer) -> None:
        self.awaiting.discard(answer.request_id)
        self.later.append(answer)

    async def collect(self, base_url: str, *, session: aiohttp.ClientSession) -> list[Answer]:
        """Take the answers Homie held for this patch, including any already read."""
        # A patch that just started does not know what it was waiting for, so it asks.
        fresh = not self.sent
        if self.awaiting or fresh:
            headers = {"Authorization": f"Bearer {self.token}"}
            url = f"{base_url.rstrip('/')}/ws"
            async with session.ws_connect(url, headers=headers) as ws:
                await ws.send_str(self.build_hello().model_dump_json())
                # The failure answer to this marks the end of what was held.
                await ws.send_str("{}")
                while True:
                    answer = Answer.model_validate_json(await ws.receive_str())
                    # "invalid" answers our end mark, so everything held has arrived.
                    ended = not fresh and answer.request_id not in self.awaiting
                    if ended or answer.request_id == "invalid":
                        break
                    self._arrived(answer)
        taken, self.later = self.later, []
        return taken


def present_answer(answer: Answer, parts: Iterable[Part]) -> str:
    """Render what a patch with these working parts presents for an answer (R10).

    A patch with a screen shows the display text and list lines first; one without a
    screen speaks first. If the answer has neither kind of wording, the light or buzzer
    signal is shown. The outcome status always leads, so no answer prints a blank line.
    """
    display = ([answer.shown] if answer.shown else []) + [f"- {x}" for x in answer.lines if x]
    speech = [answer.spoken] if answer.spoken else []
    first, second = (display, speech) if "screen" in parts else (speech, display)
    words = first or second
    if not words and answer.signal != "none":
        words = [f"signal: {answer.signal}"]
    head = f"[{answer.status}]"
    if not words:
        return head
    return "\n".join([f"{head} {words[0]}", *words[1:]])


async def run_standin_cli_async(
    argv: Sequence[str],
    *,
    lines: Iterable[str],
    out: TextIO,
) -> None:
    """Pair a stand-in patch and send each non-empty typed line over WebSocket."""
    parser = argparse.ArgumentParser(prog="homie-standin")
    parser.add_argument("preset", choices=sorted(PRESETS))
    parser.add_argument("--url", required=True)
    parser.add_argument("--code", required=True)
    parser.add_argument("--language", choices=LANGUAGES, default="en")
    args = parser.parse_args(list(argv))
    patch = StandInPatch(str(args.preset), language=args.language)
    async with aiohttp.ClientSession() as session:
        await patch.pair_http(str(args.url), str(args.code), session=session)
        for idx, raw_line in enumerate(lines, start=1):
            text = raw_line.strip()
            if not text:
                continue
            patch.hold_talk()
            try:
                ans = await patch.send_over_ws(str(args.url), f"cli-{idx}", text, session=session)
            finally:
                patch.release_talk()
            held, patch.later = patch.later, []
            out.writelines(f"{present_answer(e, patch.working_parts)}\n" for e in held)
            out.write(f"{present_answer(ans, patch.working_parts)}\n")


def run_standin_cli(argv: Sequence[str]) -> None:
    """Synchronous CLI entrypoint for `python -m tests.standins`."""
    asyncio.run(run_standin_cli_async(argv, lines=sys.stdin, out=sys.stdout))
