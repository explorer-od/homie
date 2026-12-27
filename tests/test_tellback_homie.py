"""Tellback on this project itself: its first scenario, on the real disk and web server."""

import json
import shutil
from pathlib import Path

import pytest

from tellback.live import Live
from tellback.page import page
from tellback.reader import git
from tellback.record import SHOWN
from tellback.truth import body, made_up

ROOT = Path(__file__).resolve().parents[1]
REQUEST = "contracts/schemas/homie.request.1.schema.json"
SHAMPOO = "harness/app/scenarios/test_shampoo.py"
STORE = "harness/adapters/sqlcipher/store.py"


def quiet(*_: object) -> None:
    """Hear nothing."""


def played(root: Path) -> tuple[Live, dict]:
    """The page after a real run of the shampoo request."""
    live = Live(root, quiet)
    assert live.play([t for t in live.known() if t.startswith(SHAMPOO)]) == ""
    return live, body(page(root, live.news())[0])


@pytest.fixture(scope="module", autouse=True)
def cache(tmp_path_factory: pytest.TempPathFactory) -> None:
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("XDG_CACHE_HOME", str(tmp_path_factory.mktemp("cache")))
        yield


@pytest.fixture(scope="module")
def shown() -> tuple[Live, dict]:
    return played(ROOT)


@pytest.fixture
def copy(tmp_path: Path) -> Path:
    """Another checkout, to change something in."""
    root = tmp_path / "copy"
    for path in git(ROOT, "ls-files", "-z", "-co", "--exclude-standard").split("\0"):
        if path and (ROOT / path).is_file():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / path, root / path)
    git(root, "init", "-q")
    return root


def change(file: Path, was: str, now: str) -> None:
    text = file.read_text("utf-8")
    assert was in text
    file.write_text(text.replace(was, now), "utf-8")


def routes(told: dict, setting: str) -> dict[str, dict]:
    return {r["title"]: r for r in told["scenarios"][0]["routes"] if r["setting"] == setting}


def test_every_route_passes_and_every_value_comes_from_its_run(shown: tuple[Live, dict]) -> None:
    live, told = shown
    assert {r["result"] for r in told["scenarios"][0]["routes"]} == {"passed"}
    assert told["problems"] == []
    assert made_up(told, live.runs, live.story.types) == []


def test_the_good_route_goes_from_the_door_to_the_real_disk_and_back(
    shown: tuple[Live, dict],
) -> None:
    good = routes(shown[1], "real")["It goes on the list"]
    names = [shown[1]["stations"][x["station"]]["name"] for x in good["steps"]]
    assert names[0] == "Web server"
    assert "Encrypted store" in names
    assert not any(x["stand_in"] for x in good["steps"])
    assert "Added Shampoo" in good["ends"]
    assert [x["returned"] for x in good["looks"]] == ["Shampoo"]


def test_no_key_of_the_test_home_is_on_the_page(shown: tuple[Live, dict]) -> None:
    keys = [
        x["got"]["token"]
        for r in shown[1]["scenarios"][0]["routes"]
        for x in r["steps"]
        if x["got"].get("token")
    ]
    assert keys
    assert all(len(key.removesuffix("…")) == SHOWN for key in keys)


def test_the_page_opens_on_what_homie_says_wrongly(shown: tuple[Live, dict]) -> None:
    """The disk saves, its reply is lost, and Homie says that nothing was saved."""
    [found] = shown[1]["findings"]
    assert found["says"] == "It says that nothing was kept, but “Shampoo” is there."


def test_without_saving_the_real_routes_fail_and_the_pretend_ones_cannot_tell(copy: Path) -> None:
    change(copy / STORE, '"INSERT INTO entries "', '"INSERT OR IGNORE INTO entries "')
    change(
        copy / STORE,
        '"VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)"',
        '"SELECT ?, ?, ?, ?, ?, ?, ?, ?, 1 WHERE 0"',
    )
    _, told = played(copy)
    good = "It goes on the list"
    assert routes(told, "real")[good]["result"] == "failed"
    assert routes(told, "pretend")[good]["result"] == "passed"
    assert {"failed", "pretend"} <= {f["kind"] for f in told["findings"]}


def test_the_page_follows_the_project_and_holds_none_of_its_words_itself(
    copy: Path, shown: tuple[Live, dict]
) -> None:
    for file, was, now in (
        ("harness/gate/SPEC.md", "| Name | Gate |", "| Name | Doorkeeper |"),
        (SHAMPOO, "Shampoo", "Milk"),
        (REQUEST, "Words captured while the talk control was held.", "What was said."),
    ):
        change(copy / file, was, now)
    _, told = played(copy)
    good = routes(told, "real")["It goes on the list"]
    assert "Added Milk to the list" in good["ends"]
    assert "Doorkeeper" in [told["stations"][x["station"]]["name"] for x in good["steps"]]
    message = next(x["in"] for x in good["steps"] if x["in"]["contract"])
    assert [h["says"] for h in message["held"] if h["name"] == "text"] == ["What was said."]
    assert "Shampoo" not in json.dumps(told["scenarios"])

    toolkit = [f for f in (ROOT / "tellback").rglob("*") if f.suffix in {".py", ".html", ".toml"}]
    own = "\n".join(f.read_text("utf-8") for f in toolkit).lower()
    others = {k: s for k, s in shown[1]["stations"].items() if not k.startswith("tellback")}
    words = [*shown[1]["contracts"], *(s["job"] for s in others.values() if s["job"])]
    words += [r["title"] for r in shown[1]["scenarios"][0]["routes"]]
    assert [w for w in words if w.lower() in own] == []
