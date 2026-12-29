"""Check scope separation, conflicts, failures and recovery in settings (015 R2)."""

import pytest

from contracts.generated.homie_preferences_1 import Preferences
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError, StorageFullError
from harness.ports.storage import FakeStore
from harness.records.preferences import InvalidPreferencesError, SettingsRecord
from harness.records.service import RecordsService


def edit(language: str, revision: int = 0) -> Preferences:
    return Preferences(format="homie.preferences/1", revision=revision, language=language)


@pytest.mark.proves("REC-1", kind="many steps")
@pytest.mark.proves("REC-2", kind="again")
def test_rec1_reset_and_replay_never_overwrite_a_sibling_or_another_home() -> None:
    records = RecordsService(FakeStore(), FakeClock())
    family, first, second, neighbor = (
        SettingsRecord(records, home, who)
        for home, who in (("a", None), ("a", "m1"), ("a", "m2"), ("b", "m1"))
    )
    assert family.read() == edit("")
    for record, language in zip(
        (family, first, second, neighbor), ("mr", "hi", "en", "mr"), strict=True
    ):
        assert record.save(edit(language))
    assert first.save(edit("", 1))
    assert not first.save(edit("hi"))
    assert first.read() == edit("", 2)
    assert family.read() == edit("mr", 1)
    assert second.read() == edit("en", 1)
    assert neighbor.read() == edit("mr", 1)


@pytest.mark.proves("REC-2", kind="broken line")
def test_rec2_full_disk_preserves_the_entire_last_good_revision() -> None:
    store = FakeStore()
    records = RecordsService(store, FakeClock())
    target = SettingsRecord(records, "a", "m1")
    other = SettingsRecord(records, "b", None)
    assert other.save(edit("hi"))
    assert target.save(edit("en"))
    store.fail_full = True
    with pytest.raises(StorageFullError):
        target.save(edit("mr", 1))
    assert target.read() == edit("en", 1)
    assert other.read() == edit("hi", 1)


@pytest.mark.proves("REC-1", kind="another's data")
def test_rec1_empty_identity_never_selects_the_shared_settings() -> None:
    records = RecordsService(FakeStore(), FakeClock())
    for home, member in (("", None), ("a", ""), ("b", "  ")):
        with pytest.raises(InvalidPreferencesError):
            SettingsRecord(records, home, member).read()


@pytest.mark.proves("REC-2", kind="many steps")
def test_rec2_ambiguous_slots_and_unrecognized_edit_fields_change_nothing() -> None:
    records = RecordsService(FakeStore(), FakeClock())
    choice = {"slot": "service", "reference": "r"}
    for extra in (
        {"outputs": ["screen", "screen"]},
        {"bindings": [choice, choice]},
        {"bindings": [{**choice, "role": "admin"}]},
        {"person": "someone"},
    ):
        for home in ("a", "b"):
            record = SettingsRecord(records, home, None)
            data = {"format": "homie.preferences/1", "revision": 0, **extra}
            with pytest.raises(InvalidPreferencesError):
                record.save(Preferences.model_validate(data))
            assert record.read() == edit("")


def test_rec2_corrupt_settings_do_not_silently_become_shared_defaults() -> None:
    records = RecordsService(FakeStore(), FakeClock())
    for home in ("a", "b"):
        records.put_kv(home, "preferences", "family", "broken")
        with pytest.raises(StorageError, match="unreadable"):
            SettingsRecord(records, home, None).read()


@pytest.mark.proves("REC-2", kind="again")
def test_rec2_future_fields_survive_read_and_invalid_stale_edits_are_refused() -> None:
    records = RecordsService(FakeStore(), FakeClock())
    for home in ("a", "b"):
        target = SettingsRecord(records, home, None)
        saved = '{"format":"homie.preferences/1","revision":1,"future_field":"keep_me"}'
        records.put_kv(home, "preferences", "family", saved)
        assert target.read().model_extra == {"future_field": "keep_me"}
        with pytest.raises(InvalidPreferencesError):
            target.save(edit("en").model_copy(update={"role": "admin"}))
        assert records.get_kv(home, "preferences", "family") == saved


def test_rec1_padded_home_and_membership_are_refused() -> None:
    records = RecordsService(FakeStore(), FakeClock())
    for home, member in (("a ", None), ("b", " m1 ")):
        with pytest.raises(InvalidPreferencesError):
            SettingsRecord(records, home, member).read()
