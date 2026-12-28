"""The review of a change: the same tests on the old and the new code."""

import json
import sys
from pathlib import Path

import pytest

from tellback import __main__ as command
from tellback.data import Data
from tellback.reader import git
from tellback.rerun import rerun
from tellback.review import Review, told, worst
from tellback.serve import Server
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


CHANGE = """
# Less tea at once

> Please sell one cup at a time

## Want
- One cup at a time `you: "one cup at a time"`

## Examples
| Kind | Given | When | Then | Test |
|---|---|---|---|---|
| works | tea | somebody asks | it is sold | `test_two` `assumed` |
| refused | too much | somebody asks | they hear no | `test_too_many` `assumed` |
| breaks | none | somebody asks | they hear why | `test_gone` `assumed` |

## Failure
Nothing is sold `code: shop.py`

## Touches
- The kiosk `assumed`

## Must not change
- The price `assumed`

## Proof
- `test_two`
"""
FORMAT = {
    "$id": "shop.order.1",
    "description": "What somebody wants.",
    "type": "object",
    "properties": {"cups": {"type": "integer"}},
}


@pytest.fixture
def changed(shop: Path) -> Path:
    """The shop with a change that touches a bit of everything."""
    change(
        shop / ".tellback/types.toml",
        "[saves]",
        '[changes]\nbase = "HEAD"\nfiles = "changes/*.md"\n[saves]',
    )
    (shop / "old.txt").write_text("a\nb\nc\n", "utf-8")
    (shop / "tea.png").write_bytes(b"\x00\x01")
    schemas = shop / "shop.order.1.schema.json"
    schemas.write_text(json.dumps(FORMAT), "utf-8")
    change(
        shop / "shop.py", "    keep(cups)\n", "    if cups == 3: raise ValueError\n    keep(cups)\n"
    )
    commit(shop, "A shop")
    git(shop, "mv", "old.txt", "new.txt")
    (shop / "tea.png").write_bytes(b"\x00\x02")
    schemas.write_text(json.dumps({**FORMAT, "description": "An order."}), "utf-8")
    (shop / "changes").mkdir()
    (shop / "changes/tea.md").write_text(CHANGE.lstrip(), "utf-8")
    limit = "    if cups == 4:\n        raise ValueError('none')\n    if cups > MAX_CUPS:"
    change(shop / "shop.py", "    if cups > MAX_CUPS:", limit)
    change(shop / "shop.py", "    if cups == 3: raise ValueError\n", "")
    return shop


def heard(
    root: Path, base: str = "HEAD", head: str = "", *, quick: bool = False, fresh: bool = False
) -> tuple[Data, list[str]]:
    """What a review tells, and what it says while it works."""
    said: list[str] = []
    whole = Review(root, base, head, said.append)
    _, told = whole.tell(quick=quick, fresh=fresh)
    whole.close()
    assert not whole.folder.exists()
    return told, said


def test_every_changed_file_is_counted(changed: Path) -> None:
    told, _ = heard(changed)
    proof = told["evidence"]
    for side in ("base", "head"):
        assert proof[side]["complete"]
        assert proof[side]["cases"]
    assert any(x["hits"] for x in proof["head"]["cases"])
    files = {f["file"]: (f["more"], f["less"]) for f in told["files"]}
    assert files["new.txt"] == (0, 0)  # it only has another name
    assert files["tea.png"] == (0, 0)  # nobody can count its lines
    assert files["shop.py"] == (2, 1)
    assert files["changes/tea.md"][0] == len(CHANGE.strip().splitlines())
    parts = {p["id"]: p for p in told["parts"]}
    assert (parts["."]["code"], parts["changes"]["words"]) == (3, files["changes/tea.md"][0])


def test_the_change_is_held_against_what_was_asked(changed: Path) -> None:
    told, _ = heard(changed)
    says = [f"{x['kind']}: {x['says']}" for x in told["look"]]
    assert told["change"]["title"] == "Less tea at once"
    assert told["formats"] == ["shop.order/1"]
    assert told["results"]["test_shop.py::test_two"] == "passed"
    assert "warn: The message format shop.order/1 was changed" in says
    assert any("there is no test “test_gone”" in x for x in says)
    assert any("was changed, and “Touches” doesn't name it" in x for x in says)


def test_new_places_are_broken_and_gone_ones_are_named(changed: Path) -> None:
    told, said = heard(changed)
    places = {(a["is"], a["says"]) for a in told["asks"]}
    assert ("new", "checks that cups is 4") in places
    assert ("gone", "checks that cups is 3") in places
    assert any(x.startswith("Breaking ") for x in said)
    assert any(x["says"].endswith("and no test notices if that breaks") for x in told["look"])


def test_tel6_two_commits_are_compared_without_touching_the_folder(
    changed: Path,
) -> None:
    commit(changed, "Less tea")
    head = git(changed, "rev-parse", "--short=9", "HEAD").strip()
    (changed / "shop.py").write_text("broken (", "utf-8")
    git(changed, "stash", "-q")
    told, _ = heard(changed, "HEAD~1", "HEAD")
    assert told["head"] == head
    assert not any(w["other"] for w in told["ways"])


def test_an_older_version_borrows_the_scenarios(shop: Path) -> None:
    tests = (shop / "test_shop.py").read_text("utf-8")
    (shop / "test_shop.py").unlink()
    commit(shop, "A shop without scenarios")
    change(shop / "prices.json", "2", "3")
    commit(shop, "Another price")
    (shop / "test_shop.py").write_text(tests, "utf-8")
    told, said = heard(shop, "HEAD~1", "HEAD")
    [two] = [w for w in told["ways"] if w["title"] == "Two cups"]
    assert (two["was"]["ends"], two["now"]["ends"]) == (
        "status done, total 4",
        "status done, total 6",
    )
    assert (two["was"]["result"], two["now"]["result"]) == ("passed", "failed")
    look = [x["says"] for x in told["look"]]
    assert "“Two cups” passed with the old code, and fails now" in look
    assert "Something goes another way now, and no change file says why" in look
    assert any("Playing 1 tests again" in x for x in said)


def test_what_differs_from_run_to_run_is_no_change(
    shop: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The shop gives a free cup at every second start, with the old code and with the new."""
    starts = shop.parent / "starts"
    monkeypatch.setenv("STARTS", str(starts))
    count = '    with Path(os.environ["STARTS"]).open("a+") as file:\n        file.write("x")\n'
    count += "        free = file.tell() % 2 == 0\n"
    change(shop / "shop.py", "import json\n", "import json\nimport os\n")
    change(
        shop / "shop.py", '    return {"status": "done"', f'{count}    return {{"status": "done"'
    )
    change(shop / "shop.py", '{"status": "done", ', '{"status": "done", "free": free, ')
    commit(shop, "A shop")
    told, said = heard(shop)
    assert starts.read_text("utf-8")
    assert {w["title"]: (w["other"], w["varies"]) for w in told["ways"]} == {
        "Two cups": (False, True),
        "More than the pot holds": (False, False),
    }
    assert any("Playing 1 tests again" in x for x in said)


def test_tests_that_can_not_run_are_said(shop: Path) -> None:
    commit(shop, "A shop")
    change(shop / ".tellback/languages.toml", "tellback.record", "tellback.gone")
    _, said = heard(shop)
    assert any(": The tests could not be played: " in x for x in said)


def test_a_test_with_several_values_passed_only_if_each_did() -> None:
    assert worst(["passed", "failed", "skipped"]) == "failed"
    assert worst(["passed", "passed"]) == "passed"
    assert worst([]) == ""


def test_a_route_that_the_old_code_never_took_was_not_run() -> None:
    assert told(None)["result"] == "not run"
    assert told({"ends": "status done", "result": "passed", "looks": [{"returned": ""}]}) == {
        "ends": "status done",
        "result": "passed",
        "why": "",
        "differs": "",
        "there": "nothing",
    }


def test_a_slow_step_is_no_news(shop: Path) -> None:
    change(shop / "shop.py", "import json\n", "import json\nimport time\n")
    slow = "    time.sleep(0.1)\n    if cups > MAX_CUPS:"
    change(shop / "shop.py", "    if cups > MAX_CUPS:", slow)
    commit(shop, "A slow shop")
    assert not any(" ms" in x for x in heard(shop)[1])


def test_what_was_named_and_noticed_needs_no_second_look(changed: Path) -> None:
    change(changed / "changes/tea.md", "- The kiosk `assumed`", "- Shop `code: shop.py`")
    name = "| Name | Shop |\n"
    (changed / "SPEC.md").write_text(f"# Shop\n\n| | |\n|---|---|\n{name}", "utf-8")
    four = '\n\ndef test_four():\n    """Four cups.\n\n    Kind: breaks\n    """\n    '
    four += "with pytest.raises(ValueError):\n        sell(4)\n"
    change(changed / "test_shop.py", "from shop import", "import pytest\n\nfrom shop import")
    change(
        changed / ".tellback/types.toml", 'status = ["failed"]', 'status = ["failed"]\nerror = true'
    )
    text = (changed / "test_shop.py").read_text("utf-8")
    (changed / "test_shop.py").write_text(text + four, "utf-8")
    look = [x["says"] for x in heard(changed)[0]["look"]]
    assert not any("Touches" in x for x in look)
    assert not any("checks that cups is 4" in x for x in look)


def test_two_named_commits_are_compared_from_the_command(
    shop: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(shop, "A shop")
    change(shop / "prices.json", "2", "3")
    commit(shop, "Another price")
    file = shop.parent / "quick.html"
    words = ("HEAD~1", "HEAD", "--quick", "--save", str(file))
    assert review(shop, monkeypatch, *words) == 0
    assert "walkthroughs: 1 fails" in capsys.readouterr().out
    assert body(file.read_text("utf-8"))["review"]["quick"]


def test_an_older_commit_without_lists_borrows_todays_and_says_so(shop: Path) -> None:
    lists = shop.parent / "lists"
    (shop / ".tellback").rename(lists)
    commit(shop, "A shop without lists")
    lists.rename(shop / ".tellback")
    commit(shop, "Now with lists")
    _, heard_back = Review(shop, "HEAD~1", "HEAD", lambda _: None).tell()
    assert heard_back["evidence"]["borrowed"] == ["base"]


def test_a_reviewers_own_file_runs_on_the_new_code(shop: Path) -> None:
    commit(shop, "A shop")
    extra = shop.parent / "test_mine.py"
    extra.write_text("def test_mine():\n    assert False\n", "utf-8")
    whole = Review(shop, "HEAD", "", lambda _: None)
    _, heard_back = whole.tell(extra)
    whole.close()
    assert [c["status"] for c in heard_back["evidence"]["probe"]["cases"]] == ["failed"]


def test_a_saved_review_and_a_live_one_are_not_asked_together(
    shop: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    refused = 2
    assert review(shop, monkeypatch, "HEAD", "--interactive", "--save", "x.html") == refused
    assert "Use --save for a snapshot or --interactive" in capsys.readouterr().err


def test_the_live_review_runs_once_before_it_is_opened(
    shop: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    commit(shop, "A shop")

    def stop(_: Server) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(Server, "serve_forever", stop)
    words = ("HEAD", "--interactive", "--quick", "--no-browser", "--port", "0")
    assert review(shop, monkeypatch, *words) == 0
    assert capsys.readouterr().out.endswith("\nStopped.\n")


def test_a_test_runs_as_each_version_has_it_and_a_walkthrough_the_same_on_both(
    shop: Path,
) -> None:
    commit(shop, "A shop")
    added = 'def test_new():\n    """New."""\n\n\ndef test_two():'
    change(shop / "test_shop.py", "def test_two():", added)
    whole = Review(shop, "HEAD", "", lambda _: None)
    ran, says = rerun(whole, ["test_shop.py::test_new"])
    whole.close()
    assert set(ran["test_shop.py::test_new"]) == {"head"}
    assert says == "Ran 1 test: all passed on the new code."
    whole = Review(shop, "HEAD", "", lambda _: None)
    ran, _ = rerun(whole, ["test_shop.py::test_new"], walk=True)
    whole.close()
    assert set(ran["test_shop.py::test_new"]) == {"base", "head"}
