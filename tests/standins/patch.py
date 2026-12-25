"""Stand-in patches speaking the exact wire contracts (PAT-2, R10)."""

from typing import Literal

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request

Part = Literal["mic", "speaker", "screen", "light", "button", "buzzer"]
Language = Literal["en", "mr", "hi"]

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

    def hold_talk(self) -> None:
        self.talk_held = True

    def release_talk(self) -> None:
        self.talk_held = False

    def fail_part(self, part: Part) -> None:
        self.working_parts = [p for p in self.working_parts if p != part]

    def restore_part(self, part: Part) -> None:
        if part not in self.working_parts:
            self.working_parts.append(part)

    def disconnect(self) -> None:
        self.connected = False

    def reconnect(self) -> None:
        self.connected = True

    def build_pair(self, code: str) -> Pair:
        return Pair(
            format="homie.pair/1",
            code=code,
            label=self.label,
            parts=list(self.working_parts),
        )

    def build_hello(self) -> Hello:
        return Hello(
            format="homie.hello/1",
            patch_id=self.patch_id,
            working_parts=list(self.working_parts),
            language=self.language,
        )

    def build_request(self, request_id: str, text: str) -> Request:
        if not self.talk_held:
            raise TalkNotHeldError("talk control must be held to send words")
        if "mic" not in self.working_parts:
            raise PartFailedError("mic is not working")
        if not self.connected:
            raise DisconnectedError("patch is disconnected")
        return Request(
            format="homie.request/1",
            request_id=request_id,
            text=text,
            held=True,
            language=self.language,
        )

    def receive_answer(self, answer: Answer) -> None:
        self.last_answer = answer
