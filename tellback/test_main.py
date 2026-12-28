"""The command line: what each command does, says and gives back."""

import _thread
import runpy
import socket
import sys
import threading
from collections.abc import Callable
from pathlib import Path

import pytest

from tellback import __main__ as command
from tellback import serve
from tellback.programs import git
from tellback.serve import ADDRESS
from tellback.test_support import change
from tellback.truth import body

USAGE = 2
type Run = Callable[..., int]


@pytest.fixture
def run(shop: Path, monkeypatch: pytest.MonkeyPatch) -> Run:
    """Gives words to Tellback, as somebody in the shop's folder would."""

    def given(*words: str) -> int:
        monkeypatch.setattr(sys, "argv", ["tellback", *words, "--project", str(shop)])
        return command.main()

    return given


def test_check_passes_when_everything_fits(run: Run, capsys: pytest.CaptureFixture[str]) -> None:
    assert run("check") == 0
    assert capsys.readouterr().out.endswith("2 of 2 tests passed, 0 problems\n")


def test_check_fails_when_what_is_said_is_not_there(
    run: Run, shop: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    change(
        shop / "shop.py",
        '    return {"status": "done"',
        '    SOLD.clear()\n    return {"status": "done"',
    )
    change(shop / "test_shop.py", "sold() == [2]", "sold() == []")
    assert run("check") == 1
    said = capsys.readouterr().out
    assert "test_shop.py::test_two: It says that it is done, but “2” is not there." in said
    (shop / ".tellback/skips.toml").write_text(
        '[findings]\n"test_shop.py::test_two" = "The pot leaks"\n', "utf-8"
    )
    assert run("check") == 0
    assert "A person knows: The pot leaks" in capsys.readouterr().out


def test_claims_says_what_it_needs_to_read_them(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run("claims") == 1
    assert "[python] has no command “tags”" in capsys.readouterr().out


def test_export_saves_a_page_that_holds_the_runs(run: Run, tmp_path: Path) -> None:
    file = tmp_path / "shop.html"
    assert run("export", str(file), "--name", "Teahouse") == 0
    told = body(file.read_text("utf-8"))
    assert (told["name"], told["live"]) == ("Teahouse", False)
    assert [r["ends"] for r in told["scenarios"][0]["routes"]][1] == "status done, total 4"


@pytest.mark.parametrize("words", [["export"], ["review", "HEAD", "--save"]])
def test_tel4_a_page_that_holds_a_known_key_is_not_saved(
    run: Run, shop: Path, monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str], words: list[str],
) -> None:  # fmt: skip
    git(shop, "add", "-A")
    git(shop, "-c", "user.name=a", "-c", "user.email=a@example.org", "commit", "-qm", "A shop")
    monkeypatch.setenv("SHOP_API_KEY", "canary-in-a-title")
    change(shop / "test_shop.py", "Two cups.", "Two cups with canary-in-a-title.")
    file = shop.parent / "shop.html"
    assert run(*words, str(file)) == 1
    assert not file.exists()
    assert "looks like a key: SHOP_API_KEY" in capsys.readouterr().out


@pytest.mark.parametrize("words", [["export"], ["export", "a.html", "b.html"], ["dance"]])
def test_words_that_make_no_command_are_refused(run: Run, words: list[str]) -> None:
    with pytest.raises(SystemExit) as stopped:
        run(*words)
    assert stopped.value.code == USAGE


def test_a_folder_without_lists_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["tellback", "check", "--project", str(tmp_path)])
    with pytest.raises(SystemExit):
        runpy.run_module("tellback", run_name="__main__")
    assert "has no .tellback folder" in capsys.readouterr().err


def test_health_says_what_is_proven_and_holds_a_part_to_its_count(
    run: Run, shop: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert run("health") == 0
    assert ".: " in capsys.readouterr().out
    (shop / ".tellback/questions.toml").write_text('[hold]\n"." = 99\n', "utf-8")
    assert run("health", ".") == 1
    assert "but .tellback/questions.toml asks for 99" in capsys.readouterr().out
    assert run("health", "elsewhere") == 0


def test_health_stops_when_the_tests_can_not_run(
    run: Run, shop: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (shop / "test_shop.py").write_text("import nothing_like_this", "utf-8")
    assert run("health") == 1
    assert "nothing_like_this" in capsys.readouterr().out


def test_the_live_page_opens_and_stops_with_ctrl_c(
    run: Run, opened: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    with socket.socket() as free:
        free.bind((ADDRESS, 0))
        port = free.getsockname()[1]
    threading.Timer(1.5, _thread.interrupt_main).start()
    assert run("open", "--port", str(port)) == 0
    assert opened.read_text("utf-8") == f"http://{ADDRESS}:{port}/\n"
    assert capsys.readouterr().out.endswith("\nStopped.\n")


def test_a_port_that_is_taken_is_named_with_the_next_one(
    run: Run, capsys: pytest.CaptureFixture[str]
) -> None:
    with socket.socket() as taken:
        taken.bind((ADDRESS, 0))
        taken.listen()
        port = taken.getsockname()[1]
        assert run("open", "--no-browser", "--port", str(port)) == 1
    assert f"add --port {port + 1}" in capsys.readouterr().out


def test_an_address_that_can_not_be_had_is_not_hidden(
    run: Run, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(serve, "ADDRESS", "192.0.2.1")  # an address that no computer has
    with pytest.raises(OSError, match="assign"):
        run("open", "--no-browser", "--port", "0")


def test_an_older_python_is_told_what_is_needed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "hexversion", 0x030C0000)
    with pytest.raises(SystemExit) as stopped:
        runpy.run_path(str(Path(command.__file__).with_name("__init__.py")))
    assert "Tellback needs Python 3.13" in str(stopped.value)


def test_only_the_tests_are_told_not_each_part_that_they_go_through(
    run: Run, shop: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    change(shop / "shop.py", "import json\n", "import json\nimport time\n")
    slow = "    time.sleep(0.1)\n    if cups > MAX_CUPS:"
    change(shop / "shop.py", "    if cups > MAX_CUPS:", slow)
    assert run("check") == 0
    assert " ms" not in capsys.readouterr().out


def test_without_a_browser_the_address_is_said(run: Run, opened: Path) -> None:
    threading.Timer(1.5, _thread.interrupt_main).start()
    assert run("open", "--no-browser", "--port", "0") == 0
    assert not opened.exists()
