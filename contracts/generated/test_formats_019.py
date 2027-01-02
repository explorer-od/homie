"""Tests for 019 T01 optional contract fields on approval, grant, and preferences (R1, R6)."""

import pytest
from pydantic import ValidationError

from contracts.generated.homie_approval_1 import Approval
from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_preferences_1 import Preferences


def test_con_019_old_messages_without_new_fields_still_validate_with_empty_defaults() -> None:
    """019 T01: Existing approval, grant, and preferences messages remain valid (CON-3)."""
    approval = Approval.model_validate(
        {
            "format": "homie.approval/1",
            "approval_id": "apr-1",
            "job_id": "job-1",
            "title": "Read price",
            "details": "soap",
            "undoable": True,
            "expires_at": 1_800_000_000,
        }
    )
    assert approval.patch_name == ""

    grant = Grant.model_validate(
        {
            "format": "homie.grant/1",
            "grant_id": "grt-1",
            "patch_id": "patch-1",
            "item_id": "shop.item",
            "item_digest": "d1",
            "target_digest": "",
            "ability_id": "shop.price",
            "receiver": "Shop",
            "granted_by": "asha",
            "granted_at": 1_700_000_000,
            "ends_at": 0,
            "stopped": False,
        }
    )
    assert grant.patch_name == ""

    prefs = Preferences.model_validate({"format": "homie.preferences/1", "revision": 0})
    assert prefs.emergency_number == ""


def test_con_019_optional_patch_name_and_emergency_number_validate_and_enforce_bounds() -> None:
    """019 T01: Optional patch_name and emergency_number accept valid strings and reject excess."""
    approval = Approval.model_validate(
        {
            "format": "homie.approval/1",
            "approval_id": "apr-2",
            "job_id": "job-2",
            "title": "Read price",
            "details": "soap",
            "undoable": True,
            "expires_at": 1_800_000_000,
            "patch_name": "Fridge",
        }
    )
    assert approval.patch_name == "Fridge"

    grant = Grant.model_validate(
        {
            "format": "homie.grant/1",
            "grant_id": "grt-2",
            "patch_id": "patch-2",
            "item_id": "shop.item",
            "item_digest": "d1",
            "target_digest": "",
            "ability_id": "shop.price",
            "receiver": "Shop",
            "granted_by": "asha",
            "granted_at": 1_700_000_000,
            "ends_at": 0,
            "stopped": False,
            "patch_name": "Counter #2",
        }
    )
    assert grant.patch_name == "Counter #2"

    prefs = Preferences.model_validate(
        {"format": "homie.preferences/1", "revision": 1, "emergency_number": "112"}
    )
    assert prefs.emergency_number == "112"

    with pytest.raises(ValidationError):
        Approval.model_validate({**approval.model_dump(), "patch_name": "x" * 65})
    with pytest.raises(ValidationError):
        Grant.model_validate({**grant.model_dump(), "patch_name": "x" * 65})
    with pytest.raises(ValidationError):
        Preferences.model_validate(
            {"format": "homie.preferences/1", "revision": 1, "emergency_number": "9" * 33}
        )
