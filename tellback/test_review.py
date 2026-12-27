"""The review of a change: the same tests on the old and the new code."""

import sys
from pathlib import Path

import pytest

from tellback import __main__ as command
from tellback.reader import git
from tellback.test_support import change
from tellback.truth import body

WHO = ("-c", "user.name=a", "-c", "user.email=a@example.org")


def commit(root: Path, says: str) -> None:
    git(root, "add", "-A")
    git(root, *WHO, "commit", "-qm", says)


def review(root: Path, monkeypatch: pytest.MonkeyPatch, *words: str) -> int:
    monkeypatch.setattr(sys, "argv", ["tellback", "review", *words, "--project", str(root)])
    try:
        return command.main()
    except SystemExit as stopped:
        return int(stopped.code or 0)


def test_the_command_says_which_answers_a_change_changed(
    shop: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(shop, "A shop")
    change(shop / "shop.py", "MAX_CUPS = 5", "MAX_CUPS = 1")
    file = shop.parent / "review.html"
    assert review(shop, monkeypatch, "HEAD", "--save", str(file)) == 0
    assert "1 of 2 routes go another way now" in capsys.readouterr().out
    two = next(w for w in body(file.read_text("utf-8"))["review"]["ways"] if w["other"])
    assert two["title"] == "Two cups"
    assert (two["was"]["ends"], two["was"]["there"]) == ("status done, total 4", "2")
    assert (two["now"]["ends"], two["now"]["there"]) == (
        "status failed, total 0",
        "",
    )  # it stopped before it looked


def test_the_review_opens_in_the_browser_and_says_what_no_test_notices(
    shop: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], opened: Path
) -> None:
    commit(shop, "A shop")
    change(shop / "shop.py", "raise ValueError", "raise LookupError")
    assert review(shop, monkeypatch) == 0
    said = capsys.readouterr().out
    assert "0 of 2 routes go another way now" in said
    saved = said.rsplit("Saved ", 1)[1].strip()
    assert opened.read_text("utf-8").strip() == Path(saved).as_uri()
    Path(saved).unlink()
