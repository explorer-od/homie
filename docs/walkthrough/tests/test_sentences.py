"""Every inner part is told in a sentence, never as a bare line of code."""

import ast

import pytest

from docs.walkthrough.make.flow import Function
from docs.walkthrough.make.sentences import told
from docs.walkthrough.make.written import explained

SAID = {
    "if self.stopped: pass": "Checks whether stopped is set.",
    "if entry is None: pass": "Checks whether entry is missing.",
    "if not records: pass": "Checks whether records is empty or missing.",
    "if len(name) > 40: pass": "Checks whether name has more than 40 entries.",
    "if status in ('ask', 'no'): pass": "Checks whether status is one of “ask”, “no”.",
    "if now - start >= 5 and used: pass": "Checks whether now minus start is at least 5 and used is set.",
    "if caller.approver == True: pass": "Checks whether the caller's approver is yes.",
    "for item in self._items: pass": "Goes through the items, one item at a time.",
    "while True: pass": "Repeats until something inside ends it.",
    "while tries < 3: pass": "Repeats while tries is less than 3.",
    "return None": "Returns nothing.",
    "return self._digest(raw)": "Returns the result of digest.",
    "raise HomeGoneError('home was erased')": "Stops with the error HomeGoneError: “home was erased”.",
    "self._used = True": "Saves yes as used.",
    "total = price * count": "Works out total: price times count.",
    "row = self._records.get_kv(home_id, name)": "Calls get kv and keeps the result as row.",
    "self._log('done')": "Calls log.",
    "results.append(row)": "Adds row to results.",
    "self._config = config or Settings()": "Saves config, or a new Settings if that is empty as config.",
    "if not isinstance(payload, dict): pass": "Checks whether payload is not a dict.",
    "if not self._readable(home): pass": "Checks whether “readable” says no.",
    "path = env.get('FILE', '').strip()": "Works out path: “FILE” from env without the spaces round it.",
    "continue": "Goes on with the next one.",
    "with self._lock: pass": "Waits for its turn, so that two changes can't mix.",
    "with open(path) as file: pass": "Uses open, and closes it again at the end.",
}


@pytest.mark.parametrize("code", SAID)
def test_wlk14_a_statement_is_told_in_words(code: str):
    source = f"while True:\n    {code}" if code == "continue" else code
    node = ast.parse(source).body[0]
    assert told(node.body[0] if code == "continue" else node) == SAID[code]


@pytest.mark.parametrize(
    "code",
    [
        "x = {**a, 'b': [c for c in d if c.e(f)[1:]]}",
        "return (a or b)[c](*d, **e) if f else lambda g: g",
        "if (n := next((a for a in b), None)) is not None: pass",
        "a[b][c].d(e)(f)",
        "x, (y, *z) = f(1), g",
        "return " + " and ".join(f"left{n}.right.wrong == {n}" for n in range(30)),
    ],
)
def test_wlk14_odd_code_is_never_shown_as_code(code: str):
    said = told(ast.parse(code).body[0])
    assert said.endswith(".")
    assert len(said) <= 160
    assert not set("{}[]()=_*") & set(said)


def test_wlk14_a_part_that_does_nothing_for_the_reader_is_left_out():
    body = ast.parse("def f(a):\n    del a\n    b = 1\n    return b").body[0].body
    blocks = Function({}).body(body)
    assert [block["s"] for block in blocks] == ["Works out b: 1.", "Returns b."]


def test_wlk14_every_function_has_a_sentence_and_the_written_one_wins():
    parts = {
        "d:a.py#f": {"kind": "function", "says": "From its docstring."},
        "d:a.py#g": {"kind": "function"},
        "d:a.py#one": {"kind": "function"},
        "c:a.py#C": {"kind": "class"},
    }
    flow = {
        "d:a.py#g": [{"s": "Checks whether a is set."}, {"s": "Calls b."}, {"s": "Returns c."}],
        "d:a.py#one": [{"s": "Returns c."}],
    }
    written = {
        "a.py#f": {"does": "Adds one.", "why": "So that it counts."},
        "a.py#away": {"does": "x"},
    }
    assert explained(parts, flow, written) == ["a.py#away"]
    assert parts["d:a.py#f"] == {
        "kind": "function",
        "says": "Adds one.",
        "why": "So that it counts.",
    }
    assert parts["d:a.py#g"]["says"] == "Checks whether a is set. At the end: returns c."
    assert parts["d:a.py#one"]["says"] == "Returns c."
    assert "says" not in parts["c:a.py#C"]
