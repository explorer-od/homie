"""What one statement of Python does, in a plain sentence."""

import ast

import pytest

from tellback.sentences import LONGEST, told

SAID = {
    # what is kept
    "x = 5": "Works out x: 5.",
    "x = None": "Works out x: nothing.",
    "x = True": "Works out x: yes.",
    "x = False": "Works out x: no.",
    "x = 'tea'": "Works out x: “tea”.",
    "x = ''": "Works out x: an empty text.",
    "x = b'tea'": "Works out x: a fixed value.",
    "x: int = 5": "Works out x: 5.",
    "self.x = y": "Saves y as x.",
    "cups.tea = y": "Saves y as the cups's tea.",
    "a.b.c = y": "Saves y as c.",
    "cups['tea'] = y": "Saves y as tea from cups.",
    "cups[0] = y": "Saves y as a value.",
    "a, b = pair": "Works out a and b: pair.",
    "maxCups = 1": "Works out max Cups: 1.",
    "x += 1": "Changes x: plus 1.",
    "x **= 2": "Changes x: with 2.",
    "cups.append(one)": "Adds one to cups.",
    "cups.clear()": "Empties cups.",
    # what a value is made of
    "x = []": "Works out x: an empty list.",
    "x = {}": "Works out x: an empty table.",
    "x = [1, 2]": "Works out x: a list of values.",
    "x = {'a': 1}": "Works out x: a table of values.",
    "x = f'{a} cups'": "Works out x: a text put together from values.",
    "x = a - 1": "Works out x: a minus 1.",
    "x = a ** 2": "Works out x: a value worked out in the code.",
    "x = a or b": "Works out x: a, or b if that is empty.",
    "x = a and b": "Works out x: whether a is set and b is set.",
    "x = [*a, b][0]": "Works out x: a value worked out in the code.",
    "x = (y := 3)": "Works out x: 3.",
    "x = a if b else c": "Works out x: a or c.",
    "x = lambda: 1": "Works out x: a value worked out in the code.",
    # what is called
    "x = pour(1)": "Calls pour and keeps the result as x.",
    "x = await pour(1)": "Calls pour and keeps the result as x.",
    "x = Cup(1)": "Works out x: a new Cup.",
    "x = doors[0]()": "Calls a function and keeps the result as x.",
    "x = a.strip()": "Works out x: a without the spaces round it.",
    "x = a.lower()": "Works out x: a in small letters.",
    "x = a.encode()": "Works out x: a.",
    "x = ', '.join(names)": "Works out x: names joined into one text.",
    "x = a.get('tea', 1)": "Works out x: “tea” from a.",
    "x = max(a, b)": "Works out x: the largest of some values.",
    "x = min(a, b)": "Works out x: the smallest of some values.",
    "x = any(a)": "Works out x: whether any of them fit.",
    "x = len(a)": "Works out x: the number of a.",
    "x = str(a)": "Works out x: a.",
    "pour(1)": "Calls pour.",
    "await pour(1)": "Calls pour.",
    # what is checked
    "if a: pass": "Checks whether a is set.",
    "if True: pass": "Checks whether always.",
    "if 0: pass": "Checks whether never.",
    "if not a: pass": "Checks whether a is empty or missing.",
    "if not isinstance(a, Cup): pass": "Checks whether a is not a Cup.",
    "if isinstance(a, Cup): pass": "Checks whether a is a Cup.",
    "if not fits(a): pass": "Checks whether “fits” says no.",
    "if not (a and b): pass": "Checks whether this does not hold: a is set and b is set.",
    "if fits(a) or b: pass": "Checks whether “fits” says yes or b is set.",
    "if a is None: pass": "Checks whether a is missing.",
    "if a is not None: pass": "Checks whether a is there.",
    "if a in (1, 2): pass": "Checks whether a is one of 1, 2.",
    "if a not in {1}: pass": "Checks whether a is not one of 1.",
    "if a in b: pass": "Checks whether a is in b.",
    "if a >= 3: pass": "Checks whether a is at least 3.",
    "if len(a) > 3: pass": "Checks whether a has more than 3 entries.",
    "if 1 < a < 3: pass": "Checks whether a lies between 1 and 3.",
    "if 1 < a < b < 3: pass": "Checks whether a value worked out in the code.",
    # where it goes next
    "for a in cups: pass": "Goes through the cups, one a at a time.",
    "for a, b in cups(): pass": "Goes through the result of cups.",
    "while True: pass": "Repeats until something inside ends it.",
    "while a: pass": "Repeats while a is set.",
    "match a:\n    case 1: pass": "Chooses by a.",
    "return": "Returns nothing.",
    "return a": "Returns a.",
    "raise": "Passes the same error on.",
    "raise ValueError('no tea')": "Stops with the error ValueError: “no tea”.",
    "raise ValueError": "Stops with the error ValueError.",
    "raise shop.Closed": "Stops with an error.",
    "with lock: pass": "Waits for its turn, so that two changes can't mix.",
    "with open(a) as b: pass": "Uses open, and closes it again at the end.",
    "with shop: pass": "Uses shop, and closes it again at the end.",
    "try: pass\nexcept OSError: pass": "Tries this, and is ready if it fails.",
    "continue": "Goes on with the next one.",
    "break": "Leaves the loop.",
    "def _pour_all(): pass": "Gets a small helper ready: pour all.",
    "pass": "Does one small step.",
}


@pytest.mark.parametrize("code", SAID)
def test_a_statement_is_told_in_words(code: str) -> None:
    (statement,) = ast.parse(code).body
    assert told(statement) == SAID[code]


def test_a_long_sentence_is_cut_between_two_words() -> None:
    (statement,) = ast.parse(f"x = '{'much ' * LONGEST}'").body
    said = told(statement)
    assert said.endswith("much and so on.")
    assert len(said) <= LONGEST
