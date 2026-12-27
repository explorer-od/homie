"""Breaks a copy of the project on purpose, one place at a time, to see whether its tests notice.

The project itself is never touched: every fault is written into a copy in a temporary folder.
"""

import ast
import os
import re
import shutil
import signal
import subprocess
import tempfile
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue
from typing import Any

from tellback.data import Data
from tellback.places import FUNCTIONS

LONGEST = 90
"""Seconds that one fault may take. A test that hangs because of a fault has noticed it."""


class Break(ast.NodeTransformer):
    """Changes one place in a file, and says in words what it did."""

    def __init__(self, place: Data, instead: dict[str, str]) -> None:
        self.place, self.instead, self.did = place, instead, ""

    def visit(self, node: ast.AST) -> ast.AST | None:
        """Change the node at the place, and leave every other one as it is."""
        kind, line, column = self.place["at"]
        here = (getattr(node, "lineno", 0), getattr(node, "col_offset", -1)) == (line, column)
        does = getattr(self, kind) if here and not self.did else None
        return (does(node) if does else None) or self.generic_visit(node)

    def caught(self, node: ast.AST) -> ast.AST | None:
        """The error isn't handled any more."""
        if isinstance(node, ast.ExceptHandler):
            self.did, node.body = "let the error through instead of handling it", [ast.Raise()]
            return node
        return None

    def check(self, node: ast.AST) -> ast.AST | None:
        """The check never holds."""
        if isinstance(node, ast.If):
            self.did, node.test = "took this check away", ast.Constant(value=False)
            return node
        return None

    def part(self, node: ast.AST) -> ast.AST | None:
        """One thing that must be so isn't looked at."""
        if isinstance(node, ast.expr):
            self.did = "stopped asking for this"
            return ast.Constant(value=True)
        return None

    def held(self, node: ast.AST) -> ast.AST | None:
        """Nothing is held while these lines run."""
        if isinstance(node, ast.With | ast.AsyncWith):
            self.did = "took the lock away"
            return ast.If(test=ast.Constant(value=True), body=node.body, orelse=[])
        return None

    def asks(self, node: ast.AST) -> ast.AST | None:
        """The other function isn't asked."""
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            self.did = "left this step out"
            return ast.Pass()
        if isinstance(node, ast.Call):
            self.did = "left this step out, so nothing came back"
            return ast.Constant(value=None)
        return None

    def setting(self, node: ast.AST) -> ast.AST | None:
        """A setting has another value."""
        if not isinstance(node, ast.keyword):
            return None
        new = next((v for k, v in self.instead.items() if re.fullmatch(k, node.arg)), "None")
        node.value = ast.parse(new.format(ast.unparse(node.value)), mode="eval").body
        self.did = f"gave {ast.unparse(node.value)} instead"
        return node

    def passed(self, node: ast.AST) -> ast.AST | None:
        """An error in this function stays unsaid."""
        if isinstance(node, FUNCTIONS):
            caught = ast.parse("try:\n    pass\nexcept Exception:\n    return None").body[0]
            caught.body, node.body = node.body, [caught]
            self.did = "kept the error quiet"
            return node
        return None


def broken(text: str, place: Data, instead: dict[str, str]) -> tuple[str, str]:
    """The text of a file with one fault in it, and what the fault is."""
    change = Break(place, instead)
    tree = ast.fix_missing_locations(change.visit(ast.parse(text)))
    return ast.unparse(tree), change.did


class Faults:
    """A few copies of the project, side by side."""

    def __init__(
        self, root: Path, files: list[str], command: Callable[[list[str]], list[str]]
    ) -> None:
        self.command, self.folder = command, Path(tempfile.mkdtemp(prefix="tellback-faults-"))
        self.free: SimpleQueue[Path] = SimpleQueue()
        self.steady: dict[str, bool] = {}
        self.many = max(1, (os.cpu_count() or 2) - 1)
        for number in range(self.many):
            copy = self.folder / str(number)
            for file in files:
                (copy / file).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / file, copy / file)
            self.free.put(copy)

    def close(self) -> None:
        """Throw the copies away."""
        shutil.rmtree(self.folder, ignore_errors=True)

    def one(self, file: str, place: Data, tests: list[str], instead: dict[str, str]) -> Data:
        """Plant one fault, and run the tests that were at this place, the quickest first."""
        copy = self.free.get()
        text = (copy / file).read_text(encoding="utf-8")
        try:
            new, did = broken(text, place, instead)
            if not did:
                return {"did": "", "by": "", "tests": 0}
            tests = [t for t in tests if self.steady.get(t, True)]
            while tests:
                (copy / file).write_text(new, encoding="utf-8")
                by = self.run(copy, tests)
                (copy / file).write_text(text, encoding="utf-8")
                if by not in tests or self.passes(copy, by):
                    return {"did": did, "by": by, "tests": len(tests)}
                tests = [t for t in tests if t != by]
            return {"did": "", "by": "", "tests": 0}
        finally:
            (copy / file).write_text(text, encoding="utf-8")
            self.free.put(copy)

    def passes(self, copy: Path, test: str) -> bool:
        """Whether a test passes without any fault. One that doesn't can't notice anything."""
        if test not in self.steady:
            self.steady[test] = self.run(copy, [test]) == ""
        return self.steady[test]

    def run(self, copy: Path, tests: list[str]) -> str:
        """The test that noticed, or nothing."""
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        done = subprocess.Popen(  # noqa: S603
            self.command(tests), cwd=copy, env=env, text=True, start_new_session=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)  # fmt: skip
        try:
            said, _ = done.communicate(timeout=LONGEST)
        except subprocess.TimeoutExpired:
            os.killpg(done.pid, signal.SIGKILL)
            done.communicate()
            return "a test that never ended"
        if done.returncode == 0:
            return ""
        bad = [x.split(" ", 1)[1] for x in said.splitlines() if x.startswith(("FAILED ", "ERROR "))]
        named = [t for t in tests if any(x == t or x.startswith(f"{t} - ") for x in bad)]
        return next(iter(named or [x.split(" - ")[0] for x in bad]), "the project didn't start")

    def all(self, work: list[tuple[Any, ...]]) -> Iterator[tuple[int, Data]]:
        """Try many faults at the same time, and tell each result as it comes, in order."""
        with ThreadPoolExecutor(self.many) as pool:
            yield from enumerate(pool.map(lambda w: self.one(*w), work))
