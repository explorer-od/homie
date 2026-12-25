"""Stand-in patches speaking the exact wire contracts (stub for red commit)."""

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
    """Simulated hardware patch speaking the real message contracts (stub)."""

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
        raise NotImplementedError

    def release_talk(self) -> None:
        raise NotImplementedError

    def fail_part(self, part: Part) -> None:
        raise NotImplementedError

    def restore_part(self, part: Part) -> None:
        raise NotImplementedError

    def disconnect(self) -> None:
        raise NotImplementedError

    def reconnect(self) -> None:
        raise NotImplementedError

    def build_pair(self, code: str) -> Pair:
        raise NotImplementedError

    def build_hello(self) -> Hello:
        raise NotImplementedError

    def build_request(self, request_id: str, text: str) -> Request:
        raise NotImplementedError

    def receive_answer(self, answer: Answer) -> None:
        raise NotImplementedError
