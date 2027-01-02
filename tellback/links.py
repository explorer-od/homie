"""Finds which part really uses which, from the imports in the code. The notes are only compared."""

import ast
import posixpath
import sys
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from tellback.data import Data
from tellback.parts import Parts
from tellback.reader import CODE
from tellback.roles import boundary

TESTS = {"tests", "fixture"}
"""What may use everything, so it says nothing about how the parts depend on each other."""
RUNNING = {"import_module", "__import__"}


class Links:
    """The imports of one checkout, each led to the file that it names."""

    def __init__(self, parts: Parts) -> None:
        self.parts, self.trees = parts, parts.reader.trees
        self.files = set(self.trees)
        self.folders = {str(p) for f in self.files for p in Path(f).parents}
        self.used: dict[tuple[str, str], list[list[object]]] = defaultdict(list)
        self.outside: dict[str, set[str]] = defaultdict(set)
        self.running: list[list[object]] = []
        self.missing: list[list[object]] = []

    def start(self, file: str) -> str:
        """The folder from which this file's own package is imported."""
        at = posixpath.dirname(file)
        while posixpath.join(at, "__init__.py") in self.files:
            at = posixpath.dirname(at)
        return at

    def find(self, path: str) -> str:
        """The file that holds what this path names, or nothing."""
        ways = (f"{path}.py", posixpath.join(path, "__init__.py"))
        return next((w for w in ways if w in self.files), "")

    def lead(self, base: str, name: str) -> str:
        """The file behind a name inside a module: the name's own file, or the module's."""
        return self.find(posixpath.join(base, name)) or self.find(base) if base else self.find(name)

    def read(self, file: str) -> None:
        """Note every import of one file."""
        for node in ast.walk(self.trees[file]):
            if isinstance(node, ast.Import):
                for one in node.names:
                    self.note(file, node.lineno, one.name.replace(".", "/"), "")
            elif isinstance(node, ast.ImportFrom):
                for one in node.names:
                    self.from_(file, node, one.name)
            elif isinstance(node, ast.Call) and RUNNING & {
                getattr(node.func, "id", ""),
                getattr(node.func, "attr", ""),
            }:
                self.running.append([file, node.lineno])

    def from_(self, file: str, node: ast.ImportFrom, name: str) -> None:
        """Note one name that is taken from a module."""
        module = (node.module or "").replace(".", "/")
        if not node.level:
            self.note(file, node.lineno, module, name)
            return
        at = posixpath.dirname(file)
        for _ in range(node.level - 1):
            at = posixpath.dirname(at)
        self.keep(file, node.lineno, self.lead(posixpath.join(at, module).rstrip("/"), name))

    def note(self, file: str, line: int, module: str, name: str) -> None:
        """Lead one whole import to a file of the project, or to a package from outside."""
        roots = list(dict.fromkeys([self.start(file), "", "src"]))
        paths = [posixpath.join(root, module) for root in roots]
        if found := next(filter(None, (self.lead(p, name) for p in paths)), ""):
            self.keep(file, line, found)
            return
        first = module.split("/", maxsplit=1)[0]
        if any(posixpath.join(root, first) in self.folders for root in roots):
            self.keep(file, line, "")
        elif first not in sys.stdlib_module_names:
            self.outside[self.parts.station(file)].add(first)

    def keep(self, file: str, line: int, found: str) -> None:
        """Keep one use, once for each line, or say that nothing stands where it points."""
        if not found:
            self.missing.append([file, line])
            return
        here, there = self.parts.station(file), self.parts.station(found)
        if here != there and [file, line] not in self.used[here, there]:
            self.used[here, there].append([file, line])

    def told(self, user: str, used: str) -> bool | None:
        """Whether the used part's own document names who uses it. None: it names nobody."""
        reader = self.parts.reader
        home, away = (reader.folder_of(x) if x in self.files else x for x in (used, user))
        if home == away or not (doc := reader.header(home)):
            return None
        named = boundary(reader.root, doc, home, [])["consumers"]
        return any(away == n or away.startswith(f"{n}/") for n in named) if named else None


def unread(inventory: list[list[str]], files: set[str]) -> Iterator[list[object]]:
    """Code in a language whose imports can't be read yet."""
    for file, _, role, _ in inventory:
        if role not in TESTS and file not in files and Path(file).suffix in CODE:
            yield [file, 1]


def connections(parts: Parts, inventory: list[list[str]]) -> Data:
    """Every use of one part by another, where it stands, and what couldn't be seen."""
    links = Links(parts)
    read = [f for f, _, role, _ in inventory if role not in TESTS and f in links.files]
    for file in read:
        links.read(file)
    return {
        "links": [
            {"from": a, "to": b, "at": at, "told": links.told(a, b)}
            for (a, b), at in sorted(links.used.items())
            if at
        ],
        "outside": {part: sorted(names) for part, names in sorted(links.outside.items())},
        "read": read,
        "blind": {
            "language": list(unread(inventory, links.files)),
            "running": links.running,
            "missing": links.missing,
        },
    }
