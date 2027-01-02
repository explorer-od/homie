"""Regression tests for 019 R3 live grant closure without consuming approval closures."""

from typing import cast

from aiohttp import web

from contracts.generated.homie_grant_1 import Grant
from harness.adapters.web.live_items import (
    QUESTION_CLOSED,
    LivePeer,
    closed_grants,
    closed_questions,
    record_seen,
)


def _fake_peer(seen: set[str]) -> LivePeer:
    return LivePeer(
        ws=cast("web.WebSocketResponse", object()),
        token="",
        source="s",
        seen=seen,
        spoke=True,
    )


def test_adp2_019_idle_grant_closure_does_not_drop_pending_approval_closure() -> None:
    """019 R3: closed_grants leaves ask:* keys intact so closed_questions still delivers close."""
    peer = _fake_peer({"ask:closed-fixture"})
    grant = Grant(
        format="homie.grant/1",
        grant_id="grt-1",
        patch_id="patch-1",
        item_id="demo.shop",
        item_digest="d1",
        target_digest="t1",
        ability_id="demo.shop.find",
        receiver="demo shop",
        granted_by="admin",
        granted_at=100,
        ends_at=0,
        stopped=False,
        patch_name="Fridge",
    )
    record_seen(peer, grant)

    # Idle poll runs closed_grants first with empty waiting list: grant closes, ask:* stays intact.
    ended = closed_grants(peer, set(peer.seen), [])
    assert len(ended) == 1
    assert isinstance(ended[0].said, Grant)
    assert ended[0].said.grant_id == "grt-1"
    assert ended[0].said.stopped is True
    assert "ask:closed-fixture" in peer.seen

    # Subsequent closed_questions still sees ask:closed-fixture and emits QUESTION_CLOSED.
    closed = closed_questions(peer, set(peer.seen), [])
    assert len(closed) == 1
    assert closed[0].said.model_dump()["shown"] == QUESTION_CLOSED
    assert "ask:closed-fixture" not in peer.seen


def test_adp2_019_closed_grants_skips_missing_cached_grant() -> None:
    """019 R3: closed_grants ignores a grant key in seen with no cached Grant object."""
    peer = _fake_peer({"grant:orphan-id:False"})
    assert closed_grants(peer, set(peer.seen), []) == []
    assert "grant:orphan-id:False" not in peer.seen
