"""Delivery: fits an Answer to the patch's working parts and audience (stub)."""

from dataclasses import dataclass

from contracts.generated.homie_answer_1 import Answer


@dataclass(frozen=True)
class DeliveryTarget:
    """Capabilities and sharing status of the target patch."""

    working_parts: tuple[str, ...]
    shared_patch: bool = True
    private_answer: bool = False
    shared_this_answer: bool = False


@dataclass(frozen=True)
class DeliveryResult:
    """Adapted answer for the patch plus optional private phone payload."""

    patch_answer: Answer
    phone_answer: Answer | None = None


def deliver(answer: Answer, target: DeliveryTarget) -> DeliveryResult:
    """Adapt an Answer for the target patch's working parts and privacy rules (stub)."""
    raise NotImplementedError
