"""Concurrent settings edits through two independent encrypted stores (015 R2)."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest

from contracts.generated.homie_preferences_1 import Preferences
from harness.adapters.sqlcipher.store import SqlCipherStore
from harness.ports.clock import FakeClock
from harness.ports.errors import StorageError
from harness.records.preferences import SettingsRecord
from harness.records.service import RecordsService


@pytest.mark.proves("REC-2", kind="at once")
@pytest.mark.proves("REC-4", kind="many steps")
def test_rec2_one_edit_wins_then_reopen_and_erase_only_its_home(tmp_path: Path) -> None:
    def open_record(home: str, member: str) -> SettingsRecord:
        disk = SqlCipherStore(tmp_path, "x" * 64)
        return SettingsRecord(RecordsService(disk, FakeClock()), home, member)

    def choose(language: str) -> Preferences:
        return Preferences(format="homie.preferences/1", revision=0, language=language)

    ready = Barrier(2, timeout=10)

    def race(language: str) -> bool:
        target = open_record("a", "m1")
        assert target.read().revision == 0
        ready.wait()
        return target.save(choose(language))

    assert open_record("b", "m1").save(choose("en"))
    assert open_record("a", "m2").save(choose("hi"))
    with ThreadPoolExecutor(max_workers=2) as pool:
        won = list(pool.map(race, ("hi", "mr")))
    assert sorted(won) == [False, True]
    saved = open_record("a", "m1").read()
    assert saved.language == ("hi" if won[0] else "mr")
    assert saved.revision == 1
    assert open_record("a", "m2").read().language == "hi"
    open_record("a", "m1").records.erase_home("a")
    with pytest.raises(StorageError):
        open_record("a", "m1").read()
    assert open_record("b", "m1").read().language == "en"
