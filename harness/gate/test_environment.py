"""Family defaults, personal overrides and denial on a stale snapshot (015 R1, R3)."""

from dataclasses import replace

import pytest

from harness.gate.environment import Access, Binding, Selection, select_binding

FAMILY = Binding("a", "", "shared")
OTHER = Binding("b", "", "shared")
FIRST = Binding("a", "m1", "mine")
SECOND = Binding("a", "m2", "mine")
SHARED = Access("a", frozenset({FAMILY}), assigned=frozenset({"m1", "m2"}))
SIGNED = replace(SHARED, membership="m1", permitted=frozenset({FAMILY, FIRST}))


@pytest.mark.still_works("GATE-2")
def test_gate2_each_member_keeps_the_family_resource_and_can_override_it() -> None:
    assert select_binding(SHARED, family=FAMILY, personal=FIRST) == Selection("family", FAMILY)
    for resource in (FIRST, SECOND):
        actor = replace(
            SIGNED, membership=resource.membership, permitted=frozenset({FAMILY, resource})
        )
        assert select_binding(actor, family=FAMILY) == Selection("family", FAMILY)
        assert select_binding(actor, family=FAMILY, personal=resource) == Selection(
            "personal", resource
        )
        chosen = select_binding(actor, explicit=FAMILY, personal=resource)
        assert chosen == Selection("explicit", FAMILY)
    assert select_binding(SHARED) == Selection("ask")


@pytest.mark.proves("GATE-2", kind="another's data")
def test_gate2_crossed_members_and_homes_are_refused_even_with_mixed_permissions() -> None:
    mixed = frozenset({FAMILY, FIRST, OTHER, SECOND})
    one = replace(SIGNED, permitted=mixed)
    two = Access("b", mixed)
    assert select_binding(one, explicit=OTHER) == Selection("deny")
    assert select_binding(two, family=OTHER) == Selection("family", OTHER)
    assert select_binding(two, explicit=FAMILY) == Selection("deny")
    assert select_binding(one, personal=SECOND, family=FAMILY) == Selection("deny")
    assert select_binding(one, family=FIRST) == Selection("deny")
    assert select_binding(one, personal=FAMILY) == Selection("deny")
    assert select_binding(two, explicit=FIRST) == Selection("deny")
    assert select_binding(one, explicit=SECOND) == Selection("deny")
    assert select_binding(one, explicit=FIRST) == Selection("explicit", FIRST)


@pytest.mark.proves("GATE-2", kind="many steps")
def test_gate2_revoked_or_expired_personal_access_never_falls_back_to_family() -> None:
    revoked = replace(SIGNED, permitted=SHARED.permitted)
    assert select_binding(revoked, personal=FIRST, family=FAMILY) == Selection("deny")
    assert select_binding(revoked, explicit=FIRST, family=FAMILY) == Selection("deny")
    expired = replace(SHARED, personal_job=True)
    assert select_binding(expired, family=FAMILY) == Selection("deny")
    assert select_binding(replace(SIGNED, assigned=frozenset()), family=FAMILY) == Selection("deny")
    assert select_binding(replace(SHARED, home=""), family=FAMILY) == Selection("deny")
    invalid = Binding("a", "", "")
    assert select_binding(Access("a", frozenset({invalid})), family=invalid) == Selection("deny")


@pytest.mark.proves("GATE-2", kind="again")
def test_gate2_personal_patch_needs_its_one_current_member_on_every_request() -> None:
    patch = replace(SIGNED, personal_patch=True, assigned=frozenset({"m1"}))
    assert select_binding(patch, family=FAMILY) == Selection("family", FAMILY)
    for current in (
        replace(patch, membership=""),
        replace(patch, assigned=frozenset()),
        replace(patch, assigned=SHARED.assigned),
        replace(patch, membership="m2"),
    ):
        assert select_binding(current, family=FAMILY) == Selection("deny")


@pytest.mark.proves("GATE-2", kind="another's data")
def test_gate2_blank_identifiers_are_denied_even_when_listed_as_permitted() -> None:
    for binding in (Binding("   ", "", "x"), Binding("a", "", "  "), Binding("a", "   ", "x")):
        actor = Access(
            binding.home,
            frozenset({binding}),
            membership=binding.membership,
            assigned=frozenset({binding.membership}),
        )
        assert select_binding(actor, explicit=binding) == Selection("deny")
