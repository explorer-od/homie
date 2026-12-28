"""Reads a test as proof: what it set up, did and checked, and which step that shows."""

import ast
from typing import Any

from tellback.data import SHORT, Data, leaves
from tellback.places import FUNCTIONS, Named
from tellback.reader import Reader
from tellback.source import Source
from tellback.values import first


class Proof:
    """The tests of a scenario, next to what they showed."""

    def __init__(self, reader: Reader, source: Source) -> None:
        self.reader, self.source = reader, source

    def setup(self, test: str) -> list[Data]:
        """The fixtures that a test asked for: what was so before it began."""
        file, name = test.split("::")
        tree = self.reader.trees[file]
        node = self.source.locate(tree, [name.split("[")[0]])
        if isinstance(node, ast.ClassDef):
            return []
        used: list[Any] = [a.arg for a in node.args.args]
        for mark in node.decorator_list:
            if isinstance(mark, ast.Call) and "usefixtures" in ast.unparse(mark.func):
                used += [a.value for a in mark.args if isinstance(a, ast.Constant)]
        known = {n.name: n for n in tree.body if isinstance(n, FUNCTIONS)}
        return [self.shown(file, known[one]) for one in used if one in known]

    def shown(self, file: str, node: Named) -> Data:
        """One function of a test file, as it is written."""
        lines = self.reader.text(file).splitlines()
        start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
        says = first(ast.get_docstring(node)) or node.name.replace("_", " ")
        text = "\n".join(lines[start - 1 : node.end_lineno])
        return {"says": says, "file": file, "line": node.lineno, "start": start, "text": text}

    def read(self, test: str, recorded: Data, steps: list[Data], answer: Data, asked: int) -> Data:
        """The test's own code, line by line, with every check and what it saw."""
        file, name = test.split("::")
        node = self.source.locate(self.reader.trees[file], [name.split("[")[0]])
        kinds: dict[int, str] = {}
        for x in node.body[1:] if ast.get_docstring(node) else node.body:
            check = isinstance(x, ast.Assert) or (isinstance(x, ast.With) and raises(x))
            for line in range(x.lineno, (x.end_lineno or x.lineno) + 1):
                kinds[line] = "check" if check else "act"
        checks = [
            self.check(one, steps, asked) for one in recorded["proved"] if one["line"] in kinds
        ]
        for x in ast.walk(node):
            about = x.items[0].context_expr if isinstance(x, ast.With) and raises(x) else None
            if isinstance(x, ast.With) and isinstance(about, ast.Call) and "raised" in answer:
                got = f"{answer['raised']['$type']}: {answer['raised']['says']}"
                wanted = ast.unparse(about.args[0])
                row = {"line": x.lineno, "what": "the error", "expected": wanted, "actual": got}
                checks.insert(0, {**row, "steps": [steps[-1]["n"]] if steps else []})
        return {
            **self.shown(file, node),
            "kinds": kinds,
            "checks": checks,
            "setup": self.setup(test),
        }

    def check(self, one: Data, steps: list[Data], asked: int) -> Data:
        """One check that passed: what was wanted, what was there, and the step that it shows."""
        what, expected, actual = one["says"], "", one["saw"].split("\n")[0]
        try:
            wrote, saw = (ast.parse(x, mode="eval").body for x in (one["says"], actual))
        except SyntaxError:
            pass
        else:
            if isinstance(wrote, ast.Compare) and isinstance(saw, ast.Compare):
                other = "" if isinstance(wrote.ops[0], ast.Eq | ast.In) else "not "
                what = ast.unparse(wrote.left)
                expected = other + ast.unparse(saw.comparators[0])
                actual = ast.unparse(saw.left)
        looked = one["calls"] > asked  # it asked the project again, so it is about what was kept
        shown = [x for x in steps if x["keeps"]] if looked else []
        same = [x["n"] for x in shown if any(v in actual for v in texts(x["got"]))]
        same = same or [x["n"] for x in shown if "raised" in x]
        row = {"line": one["line"], "what": what, "expected": expected, "actual": actual}
        return {**row, "steps": same[-1:], "answer": not looked}


def texts(value: object) -> list[str]:
    """The longer texts inside a value."""
    return [v for _, v in leaves(value) if isinstance(v, str) and len(v) >= SHORT]


def raises(node: ast.With) -> bool:
    """Whether this block waits for an error."""
    return "raises" in ast.unparse(node.items[0].context_expr)


def table(routes: list[Data], stations: dict[str, Data]) -> Data:
    """Every part that these routes met, how far each route came, and which rules have a test."""
    met = list(dict.fromkeys(x["station"] for r in routes for x in r["steps"]))
    rows: list[Any] = []
    for one in met:
        seen = [[x for x in r["steps"] if x["station"] == one] for r in routes]
        how = ["broke" if any("raised" in x for x in xs) else "ran" if xs else "" for xs in seen]
        rows.append({"station": one, "routes": how})
    named = {r["rule"] for r in routes}
    rules = [
        {**rule, "station": one, "here": rule["id"] in named}
        for one in met
        for rule in stations[one]["rules"]
    ]
    return {"parts": rows, "rules": rules}
