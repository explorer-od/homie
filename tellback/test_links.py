"""Which part uses which: from the code, with the place, and never a guess."""

from collections.abc import Callable
from pathlib import Path

import pytest

from tellback.data import Data
from tellback.links import connections
from tellback.live import Live
from tellback.parts import Parts
from tellback.reader import CODE, names
from tellback.roles import classify

Write = Callable[[dict[str, str]], Data]
SPEC = "# {0}\n\nDoes {0}.\n\n- **Used by:** {1}\n"


@pytest.fixture
def seen(shop: Path) -> Write:
    """Writes files into the shop, and says how its parts are connected then."""

    def write(files: dict[str, str]) -> Data:
        for name, text in files.items():
            (shop / name).parent.mkdir(parents=True, exist_ok=True)
            (shop / name).write_text(text, encoding="utf-8")
        parts = Parts(shop)
        rows = [
            [f, parts.station(f), *classify(f, [], test=parts.reader.is_test(f))]
            for f in parts.reader.files
        ]
        return connections(parts, rows)

    return write


def pairs(found: Data) -> set[tuple[str, str]]:
    """Which part uses which, without the places."""
    return {(x["from"], x["to"]) for x in found["links"]}


def test_tel1_a_connection_stands_where_the_code_says(seen: Write) -> None:
    """Each connection names the file and the line of every import behind it."""
    found = seen(
        {
            "till/desk.py": "import json\nfrom stock import shelf\nimport stock.box as b\n",
            "stock/shelf.py": "TEA = 1\n",
            "stock/box.py": "BOX = 1\n",
        }
    )
    assert found["links"] == [
        {
            "from": "till",
            "to": "stock",
            "at": [["till/desk.py", 2], ["till/desk.py", 3]],
            "told": None,
        }
    ]


@pytest.mark.parametrize(
    "line",
    [
        "from stock.shelf import TEA",
        "from stock import TEA",
        "import stock",
        "def late():\n    from stock import shelf",
        "from ..stock.shelf import TEA",
        "from ..stock import *",
    ],
)
def test_tel1_every_way_to_write_an_import_counts(seen: Write, line: str) -> None:
    """A late, a relative and a whole import connect two parts as much as a plain one."""
    code = {"stock/__init__.py": "TEA = 1\n", "stock/shelf.py": "TEA = 1\n"}
    assert pairs(seen({**code, "till/desk.py": line + "\n"})) == {("till", "stock")}


def test_tel1_a_part_in_a_source_folder_is_found(seen: Write) -> None:
    """Code below src is imported without that name."""
    code = {"src/stock/__init__.py": "TEA = 1\n", "src/till/__init__.py": "import stock\n"}
    assert pairs(seen(code)) == {("src/till", "src/stock")}


def test_tel1_what_a_test_uses_is_no_connection(seen: Write) -> None:
    """A test may use everything. That says nothing about how the parts depend on each other."""
    code = {"stock/shelf.py": "TEA = 1\n", "till/desk.py": "OPEN = 1\n"}
    assert not pairs(seen({**code, "till/test_desk.py": "import stock.shelf\n"}))


def test_tel1_a_package_from_outside_is_named_and_python_itself_is_not(seen: Write) -> None:
    """What a part needs from elsewhere is told apart from what stands in this project."""
    found = seen({"till/desk.py": "import json, shiny.lamp\nfrom paper import roll\n"})
    assert found["outside"]["till"] == ["paper", "shiny"]
    assert not found["links"]


def test_tel1_a_use_that_the_notes_leave_out_is_told(seen: Write) -> None:
    """The notes name who may use a part. The code decides who does."""
    code = {
        "stock/shelf.py": "TEA = 1\n",
        "stock/SPEC.md": SPEC.format("Stock", "[till](../till/SPEC.md)"),
        "till/desk.py": "import stock.shelf\n",
        "till/inner/drawer.py": "import stock.shelf\n",
        "van/drive.py": "import stock.shelf\n",
    }
    told = {x["from"]: x["told"] for x in seen(code)["links"]}
    assert told == {"till": True, "till/inner": True, "van": False}


def test_tel1_what_could_not_be_seen_is_listed(seen: Write) -> None:
    """Another language, a name chosen while running, and a file that is gone are named."""
    found = seen(
        {
            "web/page.ts": "import './x'\n",
            "till/desk.py": "import importlib\nimportlib.import_module(name)\n",
            "van/drive.py": "from .gone import x\n__import__(name)\n",
        }
    )
    assert found["blind"] == {
        "language": [["web/page.ts", 1]],
        "running": [["till/desk.py", 2], ["van/drive.py", 2]],
        "missing": [["van/drive.py", 1]],
    }


def test_tel1_an_import_of_a_gone_file_of_this_project_is_no_outside_package(seen: Write) -> None:
    """The folder stands here, so the name isn't a package from elsewhere."""
    found = seen({"stock/shelf.py": "TEA = 1\n", "till/desk.py": "import stock.gone\n"})
    assert found["blind"]["missing"] == [["till/desk.py", 1]]
    assert not found["outside"]


def test_tel1_a_line_with_two_imports_is_one_place(seen: Write) -> None:
    """The same line is not counted twice."""
    code = {"stock/shelf.py": "TEA = 1\n", "stock/box.py": "BOX = 1\n"}
    found = seen({**code, "till/desk.py": "import stock.shelf, stock.box\n"})
    assert found["links"][0]["at"] == [["till/desk.py", 1]]


def test_tel1_every_code_file_is_read_a_test_or_listed(seen: Write, shop: Path) -> None:
    """No code file is left out without a word, and an empty one counts as read."""
    found = seen({"web/page.ts": "x\n", "till/desk.py": "", "till/test_desk.py": "A = 1\n"})
    code = {f for f in names(shop) if Path(f).suffix in CODE}
    tests = {f for f in code if Path(f).name.startswith("test_") or Path(f).name == "conftest.py"}
    unread = {f for f, _ in found["blind"]["language"]}
    assert set(found["read"]) == code - tests - unread
    assert unread == {"web/page.ts"}


def test_tel1_the_page_gets_the_connections(shop: Path) -> None:
    """What the page is made from holds them, read again when the code changes."""
    (shop / "till").mkdir()
    (shop / "till/desk.py").write_text("import shop\n", encoding="utf-8")

    def tell(kind: str, news: Data) -> None:
        """Nobody listens."""

    links = Live(shop, tell).news()["links"]
    assert pairs(links) == {("till", ".")}
