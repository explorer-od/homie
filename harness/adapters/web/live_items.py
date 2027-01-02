"""What waits for a connected patch or phone, and what it has already been told (ADP-2)."""

import asyncio
import hashlib
from dataclasses import dataclass, field

from aiohttp import web

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_preferences_1 import Preferences

QUESTION_CLOSED = "This question is closed."
WaitingItem = Answer | Approval | Grant | Preferences


@dataclass(frozen=True)
class Reply:
    """What to send back, and the name by which its message is told of."""

    said: WaitingItem
    message: str


@dataclass
class LivePeer:
    """One connected WebSocket peer eligible for live push of waiting approvals/grants."""

    ws: web.WebSocketResponse
    token: str
    source: str
    seen: set[str]
    grants: dict[str, Grant] = field(default_factory=dict[str, Grant])
    answered: set[str] = field(default_factory=set[str])
    """Questions this phone answered itself; it hears how they ended instead."""
    spoke: bool = False
    telling: asyncio.Lock = field(default_factory=asyncio.Lock)
    """Held while it is told all that waits, so that nothing is told twice."""


def name_of_approval(approval_id: str) -> str:
    """A name for an approval that no request can have: a request's id is never this long."""
    return "approval:" + hashlib.sha256(approval_id.encode()).hexdigest()


def reply_of(said: WaitingItem) -> Reply:
    """Something that waited for the caller, under the name of the message it belongs to."""
    if isinstance(said, Answer):
        return Reply(said, said.request_id)
    if isinstance(said, Grant):
        return Reply(said, name_of_approval(said.grant_id))
    if isinstance(said, Preferences):
        scope = str(getattr(said, "scope", "personal"))
        return Reply(said, f"pref:{scope}:{said.revision}")
    return Reply(said, name_of_approval(said.approval_id))


def item_key(said: WaitingItem) -> str:
    """Deduplication key for live push to an already-open WebSocket."""
    if isinstance(said, Answer):
        return f"ans:{said.request_id}:{said.status}:{said.waiting}"
    if isinstance(said, Grant):
        return f"grant:{said.grant_id}:{said.stopped}"
    if isinstance(said, Preferences):
        scope = str(getattr(said, "scope", "personal"))
        return f"pref:{scope}:{said.revision}"
    return f"ask:{said.approval_id}"


def record_seen(peer: LivePeer, item: WaitingItem) -> str:
    """Record ``item`` as seen by ``peer`` (and cache active grants for close push)."""
    key = item_key(item)
    if isinstance(item, Grant):
        peer.grants[key] = item
    peer.seen.add(key)
    return key


def is_hello(raw: str) -> bool:
    """Whether this message is likely a hello; a wrong yes only makes a push wait its turn."""
    return '"homie.hello/1"' in raw


def is_answering(key: str, raw: str) -> bool:
    """Whether this message names the question, whose id is random and so is found only there."""
    return key.startswith("ask:") and key.removeprefix("ask:") in raw


def answered_by_any(peers: list[LivePeer]) -> set[str]:
    """Every question that a connected phone has answered itself."""
    return {key for peer in peers for key in peer.answered}


def closed_questions(peer: LivePeer, shown: set[str], waiting: list[WaitingItem]) -> list[Reply]:
    """Tell a phone, once, of each approval question in ``shown`` that closed without its answer."""
    live_keys = {item_key(item) for item in waiting}
    asked = {key for key in (shown & peer.seen) - peer.answered if key.startswith("ask:")}
    closed = asked - live_keys
    peer.seen -= closed
    replies: list[Reply] = []
    for approval_id in sorted(key.removeprefix("ask:") for key in closed):
        said = Answer(
            format="homie.answer/1",
            request_id=approval_id,
            status="refused",
            shown=QUESTION_CLOSED,
        )
        replies.append(Reply(said, name_of_approval(approval_id)))
    return replies


def closed_grants(peer: LivePeer, shown: set[str], waiting: list[WaitingItem]) -> list[Reply]:
    """Tell a phone, once, of each active grant in ``shown`` that ended (without touching asks)."""
    live_keys = {item_key(item) for item in waiting}
    ended_grants = {
        key
        for key in (shown & peer.seen)
        if key.startswith("grant:") and key.endswith(":False") and key not in live_keys
    }
    peer.seen -= ended_grants
    replies: list[Reply] = []
    for key in sorted(ended_grants):
        prev = peer.grants.pop(key, None)
        if prev is not None:
            stopped = prev.model_copy(update={"stopped": True})
            replies.append(Reply(stopped, name_of_approval(prev.grant_id)))
    return replies
