"""Tests for the log file: whole lines, a full or slow disk, one file a day (ADP-1, ADP-2)."""

import errno
import io
import os
import threading
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

import pytest

from harness.adapters.file_log.file_log import FileLog, read_log
from harness.ports.errors import PortTimeoutError
from harness.ports.log import LogLine, Value
from harness.ports.test_log import NOON_S, TRACE, run_log_contract_tests

DAY_S = 86400.0
OWNER_ONLY = 0o600
Lines = list[dict[str, Value]]


def _line(at_s: float = NOON_S, **fields: Value) -> LogLine:
    return LogLine(at_s, "request.arrived", TRACE, fields)


def _write(log: FileLog, *lines: LogLine) -> None:
    for line in lines:
        log.write(line, deadline_s=1.0)
    log.flush(deadline_s=5.0)


def _events(folder: Path) -> list[object]:
    return [line["event"] for line in read_log(folder)]


def test_adp1_the_file_log_passes_the_shared_tests(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    run_log_contract_tests(FileLog(folder), lambda: list(read_log(folder)))


def test_adp1_nothing_is_made_on_the_disk_before_the_first_line(tmp_path: Path) -> None:
    FileLog(tmp_path / "logs")
    assert list(tmp_path.iterdir()) == []
    assert list(read_log(tmp_path / "logs")) == []


def test_adp1_each_day_has_a_file_only_its_owner_can_read(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    _write(FileLog(folder), _line(chars=1), _line(NOON_S + DAY_S, chars=2))
    names = ["homie-2026-12-27.jsonl", "homie-2026-12-28.jsonl"]
    assert sorted(path.name for path in folder.iterdir()) == names
    assert {path.stat().st_mode & 0o777 for path in folder.iterdir()} == {OWNER_ONLY}
    assert [line["chars"] for line in read_log(folder)] == [1, 2]


def test_adp1_days_past_the_limit_are_deleted_and_nothing_else(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    other = folder / "notes.txt"
    log = FileLog(folder, keep_days=2)
    _write(log, _line())
    other.write_text("mine")
    _write(log, _line(NOON_S + DAY_S), _line(NOON_S + 2 * DAY_S))
    kept = ["homie-2026-12-28.jsonl", "homie-2026-12-29.jsonl", "notes.txt"]
    assert sorted(path.name for path in folder.iterdir()) == kept


def _full(_file: int, _data: bytes) -> int:
    raise OSError(errno.ENOSPC, "No space left on device")


def _nearly_full(real: Callable[[int, bytes], int]) -> Callable[[int, bytes], int]:
    return lambda file, data: real(file, data[:10])


@pytest.mark.parametrize("how", ["no room", "room for a part"])
def test_adp1_a_full_disk_loses_no_line_in_silence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, how: str
) -> None:
    folder, spare = tmp_path / "logs", io.StringIO()
    log = FileLog(folder, spare=spare)
    _write(log, _line(chars=1))
    with monkeypatch.context() as disk:
        disk.setattr(os, "write", _full if how == "no room" else _nearly_full(os.write))
        _write(log, _line(chars=2), _line(chars=3))
    assert [line["chars"] for line in read_log(folder)] == [1]
    assert [part[-3] for part in spare.getvalue().splitlines(keepends=True)] == ["2", "3"]
    _write(log, _line(chars=4), _line(chars=5))
    found = list(read_log(folder))
    assert [line["event"] for line in found] == [
        "request.arrived",
        "log.lost",
        "request.arrived",
        "request.arrived",
    ]
    assert found[1]["lines"] == len(["second", "third"])
    # Nothing half written is left behind.
    assert len(found) == len((folder / "homie-2026-12-27.jsonl").read_text().splitlines())


def test_adp1_a_full_disk_and_no_output_still_counts_the_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spare = io.StringIO()
    spare.close()
    log = FileLog(tmp_path / "logs", spare=spare)
    with monkeypatch.context() as disk:
        disk.setattr(os, "write", _full)
        _write(log, _line())
    _write(log, _line())
    assert _events(tmp_path / "logs") == ["log.lost", "request.arrived"]


def test_adp1_without_a_spare_the_line_goes_to_the_servers_own_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    with monkeypatch.context() as disk:
        disk.setattr(os, "write", _full)
        _write(FileLog(tmp_path / "logs"), _line(chars=7))
    out, err = capsys.readouterr()
    assert out == ""
    assert '"chars":7' in err


def test_adp1_a_stuck_disk_never_holds_up_the_caller(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder, moving, reached = tmp_path / "logs", threading.Event(), threading.Event()
    real = os.write

    def stuck(file: int, data: bytes) -> int:
        reached.set()
        assert moving.wait(10.0)
        return real(file, data)

    log = FileLog(folder, waiting_lines=2)
    monkeypatch.setattr(os, "write", stuck)
    log.write(_line(chars=1), deadline_s=1.0)
    assert reached.wait(5.0)
    for number in (2, 3):
        log.write(_line(chars=number), deadline_s=0.01)
    with pytest.raises(PortTimeoutError):
        log.write(_line(chars=4), deadline_s=0.01)
    with pytest.raises(PortTimeoutError):
        log.flush(deadline_s=0.01)
    moving.set()
    log.flush(deadline_s=5.0)
    assert [line.get("chars", line["event"]) for line in read_log(folder)] == [1, "log.lost", 2, 3]


def test_adp1_a_flush_says_when_lines_are_still_waiting(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    moving = threading.Event()
    real = os.write

    def stuck(file: int, data: bytes) -> int:
        assert moving.wait(10.0)
        return real(file, data)

    monkeypatch.setattr(os, "write", stuck)
    log = FileLog(tmp_path / "logs")
    log.write(_line(), deadline_s=1.0)
    with pytest.raises(PortTimeoutError, match="still waiting"):
        log.flush(deadline_s=0.05)
    moving.set()
    log.flush(deadline_s=5.0)


def test_adp1_a_flood_fills_one_day_and_says_so_once(tmp_path: Path) -> None:
    folder = tmp_path / "logs"
    log = FileLog(folder, day_bytes=350)
    _write(log, *(_line(chars=number) for number in range(6)))
    assert _events(folder) == ["request.arrived"] * 3 + ["log.full"]
    _write(log, _line(NOON_S + DAY_S), _line(NOON_S + 2 * DAY_S))
    found = list(read_log(folder))[4:]
    assert [line["event"] for line in found] == ["log.lost", "request.arrived", "request.arrived"]
    assert found[0]["lines"] == len(range(6)) - 3


def test_adp1_a_line_cut_off_by_a_power_failure_is_passed_over(tmp_path: Path) -> None:
    file = tmp_path / "homie-2026-12-27.jsonl"
    file.write_text('{"event":"server.started"}\n[1]\n{"event":"request.arr')
    assert _events(tmp_path) == ["server.started"]


def test_adp1_a_day_never_grows_past_ten_megabytes_even_after_a_restart(tmp_path: Path) -> None:
    folder, most = tmp_path / "logs", 10_000_000
    folder.mkdir()
    file = folder / "homie-2026-12-27.jsonl"
    file.write_text("x" * (most - 131) + "\n")  # room for one more line, but not for two
    for _start in range(3):
        # A short line comes after the long ones, and might still have fitted.
        _write(FileLog(folder), _line(chars=1), _line(chars=1), LogLine(NOON_S, "answer.sent"))
    assert file.stat().st_size <= most
    assert _events(folder).count("log.full") == 1
    assert _events(folder)[-1] == "log.full"


def test_adp1_a_line_that_finds_no_room_in_the_queue_is_shown_later(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    moving, reached, spare = threading.Event(), threading.Event(), io.StringIO()
    real = os.write

    def stuck(file: int, data: bytes) -> int:
        reached.set()
        assert moving.wait(10.0)
        return real(file, data)

    log = FileLog(tmp_path / "logs", waiting_lines=2, spare=spare)
    monkeypatch.setattr(os, "write", stuck)
    log.write(_line(chars=0), deadline_s=1.0)
    assert reached.wait(5.0)
    for number in range(1, 7):
        with suppress(PortTimeoutError):
            log.write(_line(chars=number), deadline_s=0.01)
    moving.set()
    log.flush(deadline_s=5.0)
    # Two lines waited in the queue. No more than that are kept aside, the newest, and all count.
    assert [text[-3] for text in spare.getvalue().splitlines(keepends=True)] == ["5", "6"]
    [lost] = [line for line in read_log(tmp_path / "logs") if line["event"] == "log.lost"]
    assert lost["lines"] == len(range(3, 7))
