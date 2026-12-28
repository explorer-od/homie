"""The changes that wait on other branches."""

from pathlib import Path

from tellback.branches import branches
from tellback.reader import git
from tellback.test_review import commit


def start(shop: Path, name: str, file: str, text: str) -> None:
    git(shop, "checkout", "-q", "-b", name, "main")
    (shop / file).write_text(text, "utf-8")
    commit(shop, name)


def test_each_branch_with_changes_says_what_it_touches(shop: Path) -> None:
    git(shop, "checkout", "-q", "-b", "main")
    commit(shop, "A shop")
    start(shop, "dearer", "prices.json", '{"tea": 3}')
    start(shop, "cheaper", "prices.json", '{"tea": 1}')
    start(shop, "notes", "notes.md", "hello")
    git(shop, "branch", "-q", "same", "main")
    got = {b["name"]: b for b in branches(shop, "main", lambda _: "shop")}
    assert set(got) == {"dearer", "cheaper", "notes"}
    assert (got["dearer"]["commits"], got["dearer"]["files"], got["dearer"]["parts"]) == (
        1,
        1,
        ["shop"],
    )
    assert got["dearer"]["shares"] == [["cheaper", 1]]
    assert got["notes"]["shares"] == []
    assert got["notes"]["when"]


def test_a_base_that_is_not_there_gives_no_branches(shop: Path) -> None:
    commit(shop, "A shop")
    assert branches(shop, "nowhere", str) == []


def test_a_branch_that_is_both_here_and_far_is_listed_once(shop: Path) -> None:
    git(shop, "checkout", "-q", "-b", "main")
    commit(shop, "A shop")
    start(shop, "dearer", "prices.json", '{"tea": 3}')
    git(shop, "update-ref", "refs/remotes/origin/dearer", "dearer")
    git(shop, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/dearer")
    assert [b["name"] for b in branches(shop, "main", str)] == ["dearer"]
