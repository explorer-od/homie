"""Phone settings view: active environment, effective values, sources and resets (015 T07)."""

from dataclasses import dataclass
from typing import Literal

from app.screens.wording import text_for
from contracts.generated.homie_preferences_1 import Preferences

SettingSource = Literal["personal", "family", "default"]
CallerRole = Literal["admin", "member", "patch"]
EditScope = Literal["family", "personal"]
SESSION_FALLBACK_S = 300


@dataclass(frozen=True)
class Viewer:
    """Verified phone caller identity viewing or editing settings."""

    role: CallerRole
    member_id: str = ""


@dataclass(frozen=True)
class EffectiveEntry:
    """One effective setting row with its resolved value and where it came from."""

    slot: str
    value: str
    source: SettingSource
    source_label: str
    can_reset: bool


@dataclass(frozen=True)
class SettingsScreen:
    """Phone settings screen state showing active environment, effective rows and permissions."""

    active_environment: Literal["family", "personal"]
    can_edit_family: bool
    can_edit_personal: bool
    language_value: str
    language_source: SettingSource
    session_seconds: int
    entries: tuple[EffectiveEntry, ...]


def can_edit_scope(
    viewer: Viewer,
    scope: EditScope,
    *,
    target_member_id: str = "",
) -> bool:
    """Only admin edits family; a live member edits only their own verified member_id scope."""
    if viewer.role == "patch":
        return False
    if scope == "family":
        return viewer.role == "admin"
    clean_id = viewer.member_id.strip()
    return bool(clean_id) and clean_id == target_member_id


def reset_override(personal: Preferences, slot: str) -> Preferences:
    """Remove a personal override for ``slot`` so the member inherits the family default."""
    kept = [item for item in personal.bindings if item.slot != slot]
    return personal.model_copy(update={"bindings": kept})


def _resolve_language(
    family: Preferences, personal: Preferences | None
) -> tuple[str, SettingSource]:
    if personal is not None and personal.language:
        return personal.language, "personal"
    if family.language:
        return family.language, "family"
    return "en", "default"


def _resolve_session(family: Preferences, personal: Preferences | None) -> int:
    if personal is not None and personal.session_seconds > 0:
        return personal.session_seconds
    if family.session_seconds > 0:
        return family.session_seconds
    return SESSION_FALLBACK_S


def render_settings_screen(
    *,
    viewer: Viewer,
    family: Preferences,
    personal: Preferences | None,
    target_member_id: str = "",
    language: str = "en",
) -> SettingsScreen:
    """Build the settings screen view with effective values and source labels."""
    may_family = can_edit_scope(viewer, "family")
    may_personal = can_edit_scope(viewer, "personal", target_member_id=target_member_id)
    visible_personal = personal if may_personal else None
    if viewer.role == "patch":
        return SettingsScreen(
            active_environment="family",
            can_edit_family=False,
            can_edit_personal=False,
            language_value="en",
            language_source="default",
            session_seconds=SESSION_FALLBACK_S,
            entries=(),
        )
    fam_map = {item.slot: item.reference for item in family.bindings}
    pers_map = (
        {}
        if visible_personal is None
        else {item.slot: item.reference for item in visible_personal.bindings}
    )
    entries: list[EffectiveEntry] = []
    for slot in sorted(set(fam_map) | set(pers_map)):
        if slot in pers_map:
            source: SettingSource = "personal"
            value = pers_map[slot]
        else:
            source = "family"
            value = fam_map[slot]
        entries.append(
            EffectiveEntry(
                slot=slot,
                value=value,
                source=source,
                source_label=text_for(language, f"source_{source}"),
                can_reset=source == "personal" and may_personal,
            )
        )
    lang_val, lang_src = _resolve_language(family, visible_personal)
    return SettingsScreen(
        active_environment="personal" if visible_personal is not None else "family",
        can_edit_family=may_family,
        can_edit_personal=may_personal,
        language_value=lang_val,
        language_source=lang_src,
        session_seconds=_resolve_session(family, visible_personal),
        entries=tuple(entries),
    )
