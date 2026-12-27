"""One name and one number for everything, from one list."""

import json
from pathlib import Path

from docs.walkthrough.make.names import left_over, numbers

HERE = Path(__file__).resolve().parents[1]
NAMES = {
    "departments": [{"id": "a", "name": "Access"}, {"id": "s", "name": "Storage"}],
    "machines": [
        {"id": "store", "dept": "s", "name": "Store"},
        {"id": "door", "dept": "a", "name": "Front door"},
        {"id": "web", "dept": "a", "name": "Web server"},
    ],
    "gone": ["Key check"],
    "persons": ["knows everybody"],
}
PARTS = {
    "c:door.py#Door": {"kind": "class", "file": "door.py", "line": 3},
    "d:door.py#Door.open": {"kind": "function", "file": "door.py", "line": 9},
    "d:door.py#Door.shut": {"kind": "function", "file": "door.py", "line": 5},
    "d:keys.py#cut": {"kind": "function", "file": "keys.py", "line": 1},
    "m:door.py": {"kind": "module", "file": "door.py", "line": 1},
    "d:other.py#x": {"kind": "function", "file": "other.py", "line": 1},
}
OWN = {"door.py": "door", "keys.py": "door"}


def test_wlk13_the_order_of_the_list_decides_the_numbers():
    found = numbers(NAMES, PARTS, OWN)
    assert found["D:a"] == "1"
    assert found["D:s"] == "2"
    assert (found["x:door"], found["x:web"], found["x:store"]) == ("1.1", "1.2", "2.1")


def test_wlk13_parts_are_numbered_as_they_stand_in_the_code():
    found = numbers(NAMES, PARTS, OWN)
    order = ["c:door.py#Door", "d:door.py#Door.shut", "d:door.py#Door.open", "d:keys.py#cut"]
    assert [found[part] for part in order] == ["1.1.1", "1.1.2", "1.1.3", "1.1.4"]
    assert "d:other.py#x" not in found


def test_wlk13_no_number_is_used_twice():
    found = numbers(NAMES, PARTS, OWN)
    assert len(set(found.values())) == len(found)


def test_wlk13_a_name_that_is_gone_is_found_in_any_capitals():
    texts = {"page.js": "Ask the key check", "good.js": "Ask the front door"}
    assert left_over(NAMES, texts) == ["page.js: “Key check”"]


def test_wlk13_a_machine_spoken_of_as_a_person_is_found():
    assert left_over(NAMES, {"machines.json": "It Knows everybody here"}) == [
        "machines.json: “knows everybody”"
    ]


def test_wlk13_the_page_and_its_words_use_the_names_of_the_list():
    names = json.loads((HERE / "words/names.json").read_text(encoding="utf-8"))
    files = [*(HERE / "page").rglob("*.js"), *(HERE / "page").rglob("*.html")]
    files += [p for p in (HERE / "words").glob("*.json") if p.name != "names.json"]
    files += [*(HERE / "make").glob("*.py"), *(HERE / "record").glob("*.py")]
    assert left_over(names, {p.name: p.read_text(encoding="utf-8") for p in files}) == []
