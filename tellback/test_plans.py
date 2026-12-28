"""The plan of a project is told from its own files and from git, and never from a guess."""

from pathlib import Path

import pytest

from tellback.data import Data
from tellback.plans import plans
from tellback.reader import Reader, git
from tellback.test_review import commit
from tellback.test_support import change

SPEC = """---
id: 001
title: Sell tea
status: approved
---
- **R1** Somebody buys
  a cup of tea.
- **R2** Nobody buys six.
- **R3** Coffee, later.
"""
TASKS = """# Tasks
## T01 · The till
- **State:** planned
- **Blocker:**
- **Rule:** SHOP-1 (from R1)

## T02 · The limit
- **State:** planned
- **Blocker:** nobody knows the limit
- **Rule:** SHOP-9 (from R1 to R2)
"""


@pytest.fixture
def planned(shop: Path) -> Path:
    (shop / ".tellback/plans.toml").write_text('asks = "plans/*/spec.md"\n', "utf-8")
    (shop / "plans/001-tea").mkdir(parents=True)
    (shop / "plans/001-tea/spec.md").write_text(SPEC, "utf-8")
    (shop / "plans/001-tea/tasks.md").write_text(TASKS, "utf-8")
    git(shop, "checkout", "-q", "-b", "main")
    commit(shop, "A shop")
    return shop


def told(root: Path) -> Data:
    return plans(Reader(root), {"SHOP-1"})


def work(root: Path, branch: str) -> None:
    git(root, "checkout", "-q", "-b", branch, "main")
    (root / f"{branch.rsplit('/', maxsplit=1)[-1]}.txt").write_text("work", "utf-8")
    commit(root, "Work")
    git(root, "checkout", "-q", "main")


def merge(root: Path, branch: str, number: int) -> None:
    who = ("-c", "user.name=a", "-c", "user.email=a@example.org")
    says = f"Merge pull request #{number} from somebody/{branch}"
    git(root, *who, "merge", "-q", "--no-ff", "-m", says, branch)


def test_tel1_a_plan_is_shown_with_where_each_line_of_it_stands(planned: Path) -> None:
    one = told(planned)["plans"][0]
    assert (one["id"], one["title"], one["status"], one["stage"]) == (
        "001",
        "Sell tea",
        "approved",
        "waiting",
    )
    wants = [(w["id"], w["says"], w["line"], w["tasks"], w["stage"]) for w in one["wants"]]
    assert wants == [
        ("R1", "Somebody buys a cup of tea.", 6, ["T01", "T02"], "waiting"),
        ("R2", "Nobody buys six.", 8, ["T02"], "waiting"),
        ("R3", "Coffee, later.", 9, [], "unplanned"),
    ]
    first, second = one["tasks"]
    assert (first["title"], first["line"], first["state"]) == ("The till", 2, "planned")
    assert (first["rules"], first["unwritten"], first["open"]) == (["SHOP-1"], [], [])
    assert second["unwritten"] == ["SHOP-9"]
    assert second["open"] == [["Blocker", "nobody knows the limit"]]


def test_tel1_only_git_says_that_something_was_built(planned: Path) -> None:
    work(planned, "001/T01-till")
    work(planned, "001/T02-limit")
    merge(planned, "001/T01-till", 7)
    one = told(planned)["plans"][0]
    first, second = one["tasks"]
    assert (one["stage"], first["stage"], second["stage"]) == ("building", "merged", "branch")
    assert first["merged"][0]["number"] == "7"
    assert second["branches"] == ["001/T02-limit"]
    assert first["apart"] == "Merged in #7, but its record says “planned”"
    assert second["apart"] == "It has a branch, but its record says “planned”"
    assert [w["stage"] for w in one["wants"]] == ["building", "building", "unplanned"]


def test_tel1_a_record_that_says_done_is_not_believed_without_a_merge(planned: Path) -> None:
    change(
        planned / "plans/001-tea/tasks.md",
        "- **State:** planned\n- **Blocker:**\n",
        "- **State:** done\n",
    )
    first = told(planned)["plans"][0]["tasks"][0]
    assert first["stage"] == "waiting"
    assert first["apart"] == "Its record says “done”, but no merge of it was found"


def test_a_plan_is_merged_only_when_all_its_tasks_are(planned: Path) -> None:
    for number, branch in enumerate(("001/T01-till", "001/T02-limit"), 1):
        work(planned, branch)
        merge(planned, branch, number)
    assert told(planned)["plans"][0]["stage"] == "merged"


def test_merged_work_that_no_task_list_names_is_said(planned: Path) -> None:
    work(planned, "001/T05-cups")
    merge(planned, "001/T05-cups", 3)
    work(planned, "001/T06-mugs")
    assert [x["task"] for x in told(planned)["plans"][0]["unlisted"]] == ["T05", "T06"]


@pytest.mark.parametrize(
    ("was", "now", "stage"),
    [
        pytest.param("status: approved", "status: draft", "draft", id="nobody_approved_it"),
        pytest.param("## T0", "## Later T0", "untasked", id="no_task_is_written_down"),
    ],
)
def test_a_plan_without_a_yes_or_without_tasks_is_named(
    planned: Path, was: str, now: str, stage: str
) -> None:
    for name in ("spec.md", "tasks.md"):
        file = planned / "plans/001-tea" / name
        file.write_text(file.read_text("utf-8").replace(was, now), "utf-8")
    assert told(planned)["plans"][0]["stage"] == stage


def test_a_plan_without_a_list_of_tasks_can_still_be_read(planned: Path) -> None:
    (planned / "plans/001-tea/tasks.md").unlink()
    assert told(planned)["plans"][0]["stage"] == "untasked"


def test_tel1_without_the_main_branch_nothing_is_called_unbuilt(planned: Path) -> None:
    (planned / ".tellback/plans.toml").write_text(
        'asks = "plans/*/spec.md"\nmain = "origin/gone"\n', "utf-8"
    )
    got = told(planned)
    assert not got["main"]
    assert [t["stage"] for t in got["plans"][0]["tasks"]] == ["unknown", "unknown"]
    assert got["plans"][0]["stage"] == "unknown"
    assert got["notes"] == [
        "git knows no branch called origin/gone, so nobody knows what was built"
    ]


def test_a_project_that_names_no_plans_has_none(shop: Path) -> None:
    assert told(shop) == {"plans": [], "notes": [], "main": {}}


@pytest.mark.parametrize(
    ("line", "says"),
    [
        pytest.param("wnat = 'x'", "there is no setting wnat", id="a_name_nobody_knows"),
        pytest.param("want = '('", "want can't be read", id="a_pattern_that_is_broken"),
        pytest.param("want = '(?P<id>x)'", "want needs a group called says", id="a_missing_group"),
        pytest.param("want = 5", "want must be text", id="a_number_for_a_text"),
        pytest.param("says = 5", "says must be a table", id="a_number_for_a_table"),
        pytest.param("[words]\ndone = 5", "words.done must be a list", id="a_number_for_a_list"),
        pytest.param("= =", "plans.toml can't be read", id="a_file_that_is_broken"),
    ],
)
def test_a_wrong_line_is_named_and_changes_nothing(planned: Path, line: str, says: str) -> None:
    file = planned / ".tellback/plans.toml"
    file.write_text(file.read_text("utf-8") + line + "\n", "utf-8")
    assert says in told(planned)["notes"][0]


def test_a_project_with_other_words_and_marks_is_read_too(shop: Path) -> None:
    (shop / ".tellback/plans.toml").write_text(
        """asks = "rfcs/*.txt"
work = ""
want = '^(?P<id>\\d+)\\) (?P<says>.+)$'
[words]
approved = ["accepted"]
[says]
status = "Decision"
""",
        "utf-8",
    )
    (shop / "rfcs").mkdir()
    (shop / "rfcs/tea.txt").write_text("---\nDecision: accepted\n---\n1) Tea is hot\n", "utf-8")
    git(shop, "checkout", "-q", "-b", "main")
    commit(shop, "A shop")
    one = told(shop)["plans"][0]
    assert (one["id"], one["title"], one["stage"]) == ("tea", "tea", "untasked")
    assert [w["says"] for w in one["wants"]] == ["Tea is hot"]


def test_tel1_a_receipt_counts_only_when_its_commit_is_in_the_main_branch(planned: Path) -> None:
    file = planned / "plans/001-tea/tasks.md"
    here = git(planned, "rev-parse", "--short", "main").strip()
    text = file.read_text("utf-8")
    text = text.replace(
        "- **State:** planned", f"- **State:** merged\n- **Merge receipt:** {here}", 1
    )
    file.write_text(
        text.replace(
            "- **State:** planned", "- **State:** merged\n- **Merge receipt:** abcdef123456"
        ),
        "utf-8",
    )
    first, second = told(planned)["plans"][0]["tasks"]
    assert (first["stage"], first["apart"]) == ("merged", "")
    assert first["merged"][0]["commit"] == here
    assert second["stage"] == "waiting"
    assert second["apart"] == "Its record says “merged”, but no merge of it was found"


def test_a_branch_that_no_task_names_is_nobodys_work(planned: Path) -> None:
    before = told(planned)["plans"]
    work(planned, "tidy-up")
    assert told(planned)["plans"] == before
