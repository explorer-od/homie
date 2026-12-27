"""The log as the person who runs the server reads it (REC-5, APP-1)."""

import json
from pathlib import Path

import pytest

from harness.app import runtime as runtime_mod
from harness.app.keys import ConfigError
from harness.app.read_log import show_log
from harness.app.runtime import run_cli
from harness.ports.test_log import NOON_S

HOUR_S, DAY_S = 3600.0, 86400.0
FIRST, SECOND = "tr-aaaaaaaaaaaa", "tr-bbbbbbbbbbbb"


def _keep(folder: Path) -> None:
    lines = [
        ("2026-12-26", "11:00:00.000Z", "error", FIRST, {"event": "request.crashed"}),
        ("2026-12-27", "11:00:00.000Z", "info", FIRST, {"event": "request.arrived", "chars": 4}),
        ("2026-12-27", "11:30:00.000Z", "warn", SECOND, {"event": "request.refused"}),
    ]
    folder.mkdir()
    for day, time, level, trace, more in lines:
        text = json.dumps({"time": f"{day}T{time}", "level": level, "trace": trace, **more})
        with (folder / f"homie-{day}.jsonl").open("a") as file:
            file.write(text + "\n")


@pytest.mark.parametrize(
    ("wanted", "events"),
    [
        ("all", ["request.arrived", "request.refused"]),
        ("problems", ["request.refused"]),
        (FIRST, ["request.crashed", "request.arrived"]),
        ("tr-cccccccccccc", ["such"]),
    ],
)
def test_rec5_the_log_shows_a_day_its_problems_or_one_request(
    tmp_path: Path, wanted: str, events: list[str]
) -> None:
    _keep(tmp_path / "logs")
    shown = show_log(tmp_path / "logs", wanted, NOON_S).splitlines()
    assert len(shown) == len(events)
    for line, event in zip(shown, events, strict=True):
        assert event in line


def test_rec5_a_line_reads_from_when_to_what(tmp_path: Path) -> None:
    _keep(tmp_path / "logs")
    first = show_log(tmp_path / "logs", "all", NOON_S).splitlines()[0]
    assert first.split() == [
        "2026-12-27T11:00:00.000Z",
        "info",
        FIRST,
        "request.arrived",
        "chars=4",
    ]


def test_app1_the_command_shows_the_log_and_changes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    env = {"HOMIE_DATA_DIR": str(tmp_path / "data"), "HOMIE_MASTER_KEY": "secret-key-for-tests"}
    run_cli(["--log", "all"], env)
    assert capsys.readouterr().out == "No such lines in the log.\n"
    assert list((tmp_path / "data").iterdir()) == []

    run_cli([], env, serve=lambda *_app, **_where: None)
    capsys.readouterr()
    before = sorted((tmp_path / "data").rglob("*"))
    run_cli(["--log", "all"], env)
    assert "server.started" in capsys.readouterr().out
    assert sorted((tmp_path / "data").rglob("*")) == before

    with pytest.raises(ConfigError, match="--log takes"):
        run_cli(["--log", "yesterday"], env)


def test_app2_the_server_stops_even_when_the_last_lines_cant_be_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    env = {"HOMIE_DATA_DIR": str(tmp_path / "data"), "HOMIE_MASTER_KEY": "secret-key-for-tests"}
    monkeypatch.setattr(runtime_mod, "LAST_LINES_S", 0.0)
    served: list[int] = []
    run_cli([], env, serve=lambda *_app, **where: served.append(where["port"]))
    assert served == [8080]


def test_rec5_a_line_just_over_a_day_old_is_left_out(tmp_path: Path) -> None:
    _keep(tmp_path / "logs")
    first = NOON_S - HOUR_S  # the oldest line of the last day
    assert "request.arrived" in show_log(tmp_path / "logs", "all", first + DAY_S)
    for late_s in (0.0005, 0.001, 1.0):
        assert "request.arrived" not in show_log(tmp_path / "logs", "all", first + DAY_S + late_s)
