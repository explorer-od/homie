"""Finds where the code of a part deals with a question, such as an error or a limit.

This file reads Python. Another language needs one like it: given a file, it tells the places.
"""

import ast
import re
from collections.abc import Iterator
from typing import Any

from tellback.data import Data
from tellback.sentences import holds

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
type Named = ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
type Place = ast.stmt | ast.expr | ast.excepthandler | ast.keyword


def names(node: ast.AST) -> set[str]:
    """Every name and every one-word text in a piece of code."""
    out: set[str] = set()
    for x in ast.walk(node):
        if isinstance(x, ast.Name):
            out.add(x.id)
        elif isinstance(x, ast.Attribute):
            out.add(x.attr)
        elif isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.isidentifier():
            out.add(x.value)
    return out


def match(wanted: list[str], found: set[str]) -> bool:
    """Whether one of the names is wanted."""
    whole = re.compile("|".join(wanted) or "$.", re.IGNORECASE)
    return any(whole.fullmatch(x) for x in found)


def settings(tree: ast.AST) -> Iterator[tuple[str, object]]:
    """The numbers that a file gives a name: a limit, or how long something may take."""
    for x in ast.walk(tree):
        pairs: list[tuple[ast.AST, ast.AST | None]] = []
        if isinstance(x, ast.Assign):
            pairs = [(t, x.value) for t in x.targets]
        elif isinstance(x, ast.AnnAssign) and x.value:
            pairs = [(x.target, x.value)]
        elif isinstance(x, FUNCTIONS):
            pairs = list(zip(x.args.kwonlyargs, x.args.kw_defaults, strict=True))
        for name, value in pairs:
            word = getattr(name, "arg", None) or getattr(name, "id", "")
            if word and isinstance(value, ast.Constant) and type(value.value) in (int, float):
                yield word, value.value
                yield f"_{word}", value.value


def spot(kind: str, node: Place) -> tuple[Any, ...]:
    """Where something is, from its first letter to its last: several can begin at the same one."""
    return kind, node.lineno, node.col_offset, node.end_lineno, node.end_col_offset


class Places(ast.NodeVisitor):
    """The places in one file."""

    def __init__(self, tree: ast.AST, asks: dict[str, Data]) -> None:
        self.asks = asks
        self.found: dict[tuple[str, int, int], Data] = {}
        self.path: list[str] = []
        self.guards: list[ast.If] = []
        self.known = dict(settings(tree))
        self.visit(tree)

    def about(self, key: str, found: set[str]) -> list[str]:
        """The questions that these names are about."""
        return [q for q, ask in self.asks.items() if match(ask.get(key, []), found)]

    def add(self, kind: str, node: Place, asks: list[str], first: int, says: str) -> None:
        """Keep one place. ``first`` is the line that a test must run to have been there."""
        if asks and self.path:
            key = spot(kind, node)
            used = {n: self.known[n] for n in sorted(names(node)) if n in self.known}
            new: Data = {"kind": kind, "fn": ".".join(self.path), "line": node.lineno, "at": key,
                   "end": node.end_lineno, "first": first, "says": says, "asks": [],
                   "set": used}  # fmt: skip
            old = self.found.setdefault(key, new)
            old["asks"] += [q for q in asks if q not in old["asks"]]

    # ---- where we are

    def inside(self, node: Named) -> None:
        """Remember the name of the class or function around a place."""
        self.path.append(node.name)
        guards, self.guards = self.guards, []
        self.generic_visit(node)
        self.path.pop()
        self.guards = guards

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        """A class begins."""
        self.inside(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        """A function begins."""
        self.inside(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        """A function that can wait begins."""
        self.inside(node)

    # ---- what counts as a place

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        """An error is caught here."""
        kinds = names(node.type) if node.type else {"every error"}
        says = f"catches {' or '.join(sorted(kinds))}"
        self.add("caught", node, self.about("errors", kinds), node.body[0].lineno, says)
        self.generic_visit(node)

    def visit_If(self, node: ast.If) -> None:
        """A check. What it raises, and what it answers, are part of what it is about."""
        first = node.body[0]
        self.add("check", node, self.about("words", names(node.test)), first.lineno,
                 f"checks that {holds(node.test)}")  # fmt: skip
        if isinstance(first, ast.Return) and first.value:
            said = {x.value for x in ast.walk(first) if isinstance(x, ast.Constant)}
            self.add("check", node, self.about("words", {str(x) for x in said}), first.lineno,
                     f"checks that {holds(node.test)}")  # fmt: skip
        self.guards.append(node)
        for x in node.body:
            self.visit(x)
        self.guards.pop()
        for x in node.orelse:
            self.visit(x)

    def visit_Raise(self, node: ast.Raise) -> None:
        """An error is raised here, under a check."""
        if node.exc and self.guards:
            kinds = names(node.exc.func if isinstance(node.exc, ast.Call) else node.exc)
            guard = self.guards[-1]
            asks = [q for q in self.about("errors", kinds) if not self.asks[q].get("passes")]
            self.add("check", guard, asks, guard.body[0].lineno,
                     f"checks that {holds(guard.test)}")  # fmt: skip
        self.generic_visit(node)

    def visit_With(self, node: ast.With) -> None:
        """Something is held while the lines below it run."""
        self.holding(node)

    def visit_AsyncWith(self, node: ast.AsyncWith) -> None:
        """Something is held, and others may go on meanwhile."""
        self.holding(node)

    def holding(self, node: ast.With | ast.AsyncWith) -> None:
        """Keep the place where something is held."""
        what = {n for x in node.items for n in names(x.context_expr)}
        says = f"holds {ast.unparse(node.items[0].context_expr)}"
        self.add("held", node, self.about("words", what), node.body[0].lineno, says)
        self.generic_visit(node)

    def visit_BoolOp(self, node: ast.BoolOp) -> None:
        """One of several things that must all be so."""
        if isinstance(node.op, ast.And) and not self.in_check(node):
            for x in node.values:
                self.add("part", x, self.about("words", names(x)), x.lineno,
                         f"needs that {holds(x)}")  # fmt: skip
        self.generic_visit(node)

    def in_check(self, node: ast.expr) -> bool:
        """Whether this is the test of an “if”, which is a place by itself."""
        end = node.end_lineno or node.lineno
        return any(k[1] <= node.lineno and p["kind"] == "check" and end < p["first"]
                   for k, p in self.found.items())  # fmt: skip

    def visit_Call(self, node: ast.Call) -> None:
        """Another function is asked, by a name or with a setting that is about a question."""
        name = {getattr(node.func, "attr", None) or getattr(node.func, "id", "")}
        shown = ast.unparse(node.func)
        self.add("asks", node, self.about("calls", name), node.lineno, f"asks {shown}")
        for x in node.keywords:
            if x.arg:
                self.add("setting", x, self.about("words", {x.arg}), x.lineno,
                         f"gives {x.arg} to {shown}")  # fmt: skip
        self.generic_visit(node)


def places(tree: ast.AST, asks: dict[str, Data]) -> list[Data]:
    """Every place in one file, in the order of its lines."""
    return sorted(Places(tree, asks).found.values(), key=lambda x: (x["line"], x["kind"]))


def passed(tree: ast.AST, fn: str, error: str, asks: dict[str, Data]) -> Data | None:
    """A function that a test saw handing an error on to whoever asked it."""
    about = [q for q, a in asks.items() if a.get("passes") and match(a.get("errors", []), {error})]
    around, at = tree, None
    for name in fn.split("."):
        inner = [x for x in ast.iter_child_nodes(around)
                 if isinstance(x, (ast.ClassDef, *FUNCTIONS))]  # fmt: skip
        around = at = next((x for x in inner if x.name == name), None)
        if at is None or around is None or (name.startswith("_") and name != "__init__"):
            return None
    if at is None or not about:
        return None
    return {
        "kind": "passed", "fn": fn, "line": at.lineno, "at": spot("passed", at),
        "end": at.end_lineno, "first": at.body[0].lineno, "set": {}, "asks": about,
        "says": f"hands {error} on to whoever asked"}  # fmt: skip
