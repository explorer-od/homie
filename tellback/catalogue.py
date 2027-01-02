"""Says what each test rests on: the rule it is named after, and the checks that it makes.

Read from the code alone. A check that a program can't recognise is missed, and the page says so.
"""

import ast
from pathlib import PurePosixPath

from tellback.data import Data
from tellback.reader import Reader

type Function = ast.FunctionDef | ast.AsyncFunctionDef
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
RAISES = {"raises", "warns", "fail"}
"""The names of calls that make a test fail when something doesn't happen."""


def name_of(call: ast.Call) -> str:
    """The last word of what is called."""
    return getattr(call.func, "attr", getattr(call.func, "id", ""))


def checks(node: ast.AST) -> list[ast.AST]:
    """Everything in here that can make a test fail."""
    return [
        x
        for x in ast.walk(node)
        if isinstance(x, ast.Assert)
        or (isinstance(x, ast.Call) and (name_of(x) in RAISES or name_of(x).startswith("assert")))
    ]


class Helpers:
    """What the tests of a project share: functions, methods and what is set up for them."""

    def __init__(self, trees: dict[str, ast.Module]) -> None:
        self.own = {f: self.inside(tree) for f, tree in trees.items()}
        self.shared: dict[str, list[tuple[str, Function]]] = {}
        for file, found in self.own.items():
            for name, node in found.items():
                self.shared.setdefault(name, []).append((file, node))
        self.known: dict[tuple[str, str], int] = {}
        self.other = {f: self.names(tree) for f, tree in trees.items()}

    @staticmethod
    def inside(tree: ast.Module) -> dict[str, Function]:
        """The functions and methods of one file by name, without its tests."""
        return {
            x.name: x
            for x in ast.walk(tree)
            if isinstance(x, FUNCTIONS) and not x.name.startswith("test_")
        }

    @staticmethod
    def names(tree: ast.Module) -> dict[str, str]:
        """What another name stands for in this file, because it was imported so."""
        return {
            a.asname: a.name
            for x in ast.walk(tree)
            if isinstance(x, ast.ImportFrom)
            for a in x.names
            if a.asname
        }

    def find(self, file: str, name: str) -> tuple[str, Function] | None:
        """The one function that a name means: from this file, or the only one that has it."""
        name = self.other[file].get(name, name)
        if name in self.own[file]:
            return file, self.own[file][name]
        found = self.shared.get(name, [])
        return found[0] if len(found) == 1 else None

    def count(self, file: str, node: Function) -> int:
        """How many checks are made in what this function calls or is given."""
        key = (file, f"{node.name}:{node.lineno}")
        if key in self.known:
            return self.known[key]
        self.known[key] = 0  # a function that calls itself adds nothing
        called = {name_of(x) for x in ast.walk(node) if isinstance(x, ast.Call)}
        given = {a.arg for a in [*node.args.args, *node.args.kwonlyargs]}
        for name in sorted(called | given):
            if found := self.find(file, name):
                self.known[key] += len(checks(found[1])) + self.count(*found)
        return self.known[key]


def empty(check: ast.AST) -> bool:
    """Whether a check can't fail, whatever the program does."""
    return isinstance(check, ast.Assert) and isinstance(check.test, ast.Constant)


def catalogue(reader: Reader, rules: list[Data], tests: list[Data]) -> Data:
    """Every test with how it is tied to a rule and how many checks it makes."""
    near = {"conftest.py"} | {PurePosixPath(t["id"].split("::")[0]).name for t in tests}
    files = {
        f: tree
        for f, tree in reader.trees.items()
        if PurePosixPath(f).name in near or "test" in f.rsplit("/", 1)[-1]
    }
    helpers, bodies = Helpers(files), dict[str, str]()
    nodes = {
        (f, x.name, x.lineno): x
        for f, tree in files.items()
        for x in ast.walk(tree)
        if isinstance(x, FUNCTIONS)
    }
    out: list[Data] = []
    for test in tests:
        file, name = test["id"].split("::")
        node = nodes[file, name, test["line"]]
        own, helped = checks(node), helpers.count(file, node)
        weak = ""
        if not own and not helped:
            weak = "No check was found: it only shows that nothing crashes"
        elif not helped and all(map(empty, own)):
            weak = "Its only check is always true"
        body = file + ast.dump(ast.Module(node.body, [])) + ast.dump(node.args)
        first = bodies.setdefault(body, test["id"])
        same = first if first != test["id"] and not node.decorator_list else ""
        out.append({**test, "part": reader.folder_of(file), "checks": len(own),
                    "helped": helped, "weak": weak, "same": same})  # fmt: skip
    return {"tests": out, "rules": rules}
