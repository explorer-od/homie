"""Tests for 008/T03: R9 provider export consent gate (pure policy, two homes)."""

from dataclasses import replace

from harness.gate.memory_export import (
    ExportCheck,
    ExportGrant,
    can_manage_export,
    check_memory_export,
)

NOW = 1_700_000_000
_BASE = ExportGrant(
    grant_id="eg-1",
    home_id="home-a",
    data_class="facts",
    owner_scope="shared",
    owner="shared",
    provider_receiver="gemini",
    granted_by="admin",
    granted_at=NOW - 10,
    ends_at=0,
    stopped=False,
)


def test_gate_008_r9_export_requires_matching_grant_provider_class_and_active_duration() -> None:
    """008 R9: remember_without_export, provider_change, expiry, revocation, and two homes."""
    req = ExportCheck(
        home_id="home-a",
        data_class="facts",
        owner_scope="shared",
        owner="shared",
        provider_receiver="gemini",
        now_s=NOW,
    )
    # No grant -> withheld (remember_without_export).
    assert not check_memory_export(req, ())

    # Active always-grant for gemini facts allows export of facts, NOT recent_talk.
    assert check_memory_export(req, (_BASE,))
    req_talk = ExportCheck("home-a", "recent_talk", "shared", "shared", "gemini", NOW)
    assert not check_memory_export(req_talk, (_BASE,))

    # Provider change (gemini -> openai) invalidates immediately.
    req_other_provider = ExportCheck("home-a", "facts", "shared", "shared", "openai", NOW)
    assert not check_memory_export(req_other_provider, (_BASE,))

    # Two-home isolation: home-a grant never authorizes home-b.
    req_home_b = ExportCheck("home-b", "facts", "shared", "shared", "gemini", NOW)
    assert not check_memory_export(req_home_b, (_BASE,))

    # Timed grant works before ends_at, withheld at/after ends_at; negative ends_at is rejected.
    g_timed = replace(_BASE, ends_at=NOW + 60)
    assert check_memory_export(req, (g_timed,))
    assert not check_memory_export(
        ExportCheck("home-a", "facts", "shared", "shared", "gemini", NOW + 60), (g_timed,)
    )
    assert not check_memory_export(req, (replace(_BASE, ends_at=-1),))

    # Revoked grant (stopped=True) is withheld immediately (revoke_during_wait).
    assert not check_memory_export(req, (replace(_BASE, stopped=True),))

    # Empty provider receiver fails closed.
    assert not check_memory_export(
        ExportCheck("home-a", "facts", "shared", "shared", "", NOW), (_BASE,)
    )


def test_gate_008_r9_personal_isolation_and_owner_authorization_rules() -> None:
    """008 R9 + owner decision: admin-only for shared, per-person for personal."""
    g_asha = replace(_BASE, owner_scope="personal", owner="asha", data_class="recent_talk")
    assert check_memory_export(
        ExportCheck("home-a", "recent_talk", "personal", "asha", "gemini", NOW), (g_asha,)
    )
    # Asha's personal export grant never authorizes Ravi or shared patch export.
    assert not check_memory_export(
        ExportCheck("home-a", "recent_talk", "personal", "ravi", "gemini", NOW), (g_asha,)
    )
    assert not check_memory_export(
        ExportCheck("home-a", "recent_talk", "shared", "shared", "gemini", NOW), (g_asha,)
    )

    # Management authorization: only admin manages shared; each person manages their own personal.
    assert can_manage_export(actor="admin", is_admin=True, owner_scope="shared", owner="shared")
    assert not can_manage_export(actor="asha", is_admin=False, owner_scope="shared", owner="shared")
    assert can_manage_export(actor="asha", is_admin=False, owner_scope="personal", owner="asha")
    assert not can_manage_export(actor="ravi", is_admin=True, owner_scope="personal", owner="asha")
    assert not can_manage_export(actor="", is_admin=False, owner_scope="personal", owner="asha")


def test_gate_008_r9_rejects_export_before_grant_start_time() -> None:
    """008 R9: a grant never authorizes export before its granted_at timestamp."""
    req_before = ExportCheck("home-a", "facts", "shared", "shared", "gemini", NOW - 11)
    assert not check_memory_export(req_before, (_BASE,))
    req_at_start = ExportCheck("home-a", "facts", "shared", "shared", "gemini", NOW - 10)
    assert check_memory_export(req_at_start, (_BASE,))
