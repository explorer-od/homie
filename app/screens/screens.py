"""Phone screens view models and notification formatting (PHN-1..3, SCR-1..3)."""

from dataclasses import dataclass
from typing import Literal

from app.screens.wording import text_for
from contracts.generated.homie_approval_1 import Approval

ScreenState = Literal["loading", "empty", "offline", "error", "ready"]
OFFER_KEYS = {
    "once": "yes_once",
    "until": "yes_until",
    "always": "yes_always",
}


@dataclass(frozen=True)
class Control:
    """One tappable control with an explicit accessible name for screen readers (PHN-3)."""

    control_id: str
    label: str
    aria_label: str


@dataclass(frozen=True)
class ApprovalCard:
    """Exact harness-written approval facts shown on the Ask/Inbox screen (PHN-1)."""

    approval_id: str
    title: str
    details: str
    receiver: str
    undo_label: str
    controls: tuple[Control, ...]


@dataclass(frozen=True)
class ScreenView:
    """State and localized copy for any phone screen (SCR-1, SCR-2)."""

    screen_id: str
    state: ScreenState
    heading: str
    status_text: str
    cards: tuple[ApprovalCard, ...] = ()


def render_approval_card(approval: Approval, language: str = "en") -> ApprovalCard:
    """Render one approval showing exact words, receiver, undoability and offered controls."""
    controls: list[Control] = []
    for offer in approval.offers:
        key = OFFER_KEYS[offer]
        label = text_for(language, key)
        controls.append(Control(key, label, f"{label}: {approval.title}"))
    for extra in ("no", "claim"):
        label = text_for(language, extra)
        controls.append(Control(extra, label, f"{label}: {approval.title}"))
    undo_key = "can_undo" if approval.undoable else "cannot_undo"
    return ApprovalCard(
        approval_id=approval.approval_id,
        title=approval.title,
        details=approval.details,
        receiver=approval.receiver,
        undo_label=text_for(language, undo_key),
        controls=tuple(controls),
    )


def render_screen(
    screen_id: str,
    state: ScreenState,
    *,
    language: str = "en",
    approvals: tuple[Approval, ...] = (),
) -> ScreenView:
    """Render any screen across loading, empty, offline, error and ready states."""
    heading = text_for(language, f"screen_{screen_id}")
    status_text = text_for(language, f"state_{state}")
    cards = tuple(render_approval_card(a, language=language) for a in approvals)
    return ScreenView(
        screen_id=screen_id,
        state=state,
        heading=heading,
        status_text=status_text,
        cards=cards,
    )


def notification_text(kind: str, language: str = "en") -> str:
    """Build a notification string that never includes private household words (SCR-3)."""
    return text_for(language, f"notify_{kind}")
