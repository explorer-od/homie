"""The folders, files, classes and functions of homie, read from the repository.

Only the department of a folder is written by hand.
"""

import ast
import re
from pathlib import PurePosixPath as P

from docs.walkthrough.make.repo import Repo

DEPARTMENTS = {
    "household": ["patch", "app", "hardware"],
    "front": ["harness/front_door", "contracts", "harness/adapters/web"],
    "understanding": ["harness/planner"],
    "library": ["harness/registry", "items"],
    "permissions": ["harness/gate"],
    "operations": ["harness/runner"],
    "records": [
        "harness/records",
        "harness/adapters/sqlcipher",
        "harness/ports/storage.py",
        "harness/ports/storage_types.py",
        "harness/ports/errors.py",
    ],
    "outside": [
        "harness/adapters/adk",
        "harness/adapters/mcp_client",
        "harness/adapters/engine_metadata.py",
        "harness/ports/engine.py",
        "harness/ports/tools.py",
    ],
    "announcements": ["harness/delivery", "harness/ports/patch_link.py"],
    "administration": [
        "harness/app",
        "harness/clock",
        "harness/adapters/clock",
        "harness/ports/clock.py",
        "harness",
    ],
    "inspectors": ["tools", "tests", ".github"],
    "papers": ["docs", "specs", ""],
}
LONGEST_PAPER, CUT_PAPER = 60_000, 4_000
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)

type Part = dict[str, object]


def department(path: str) -> str:
    """The department of a path: the one that names its longest beginning."""
    best = ("papers", -1)
    for name, folders in DEPARTMENTS.items():
        for folder in folders:
            fits = folder == "" or path == folder or path.startswith(folder + "/")
            if fits and len(folder) > best[1]:
                best = (name, len(folder))
    return best[0]


def first_line(node: ast.AST) -> str:
    """The first line of a docstring."""
    return (ast.get_docstring(node) or "").split("\n")[0]


def section(text: str, title: str) -> list[str]:
    """The points of one list in a SPEC.md."""
    found = re.search(rf"^## {title}\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    points = re.findall(r"^- (.*?)(?=\n- |\n\n|\Z)", found[1], re.M | re.S) if found else []
    return [re.sub(r"\s*\n\s+", " ", point).strip() for point in points]


def row(text: str, name: str) -> str:
    """One row of the table at the top of a SPEC.md."""
    found = re.search(rf"^\| {name} \| (.*?) \|$", text, re.M)
    return found[1].replace("**", "") if found else ""


def links(text: str, name: str) -> list[str]:
    """The folders named in a line such as May use."""
    found = re.search(rf"\*\*{name}:\*\* (.*)", text)
    return re.findall(r"\[([^\]]+)\]\(", found[1]) if found else []


def arguments(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[Part]:
    """What a function takes, without self."""
    out: list[Part] = []
    given = node.args
    named = given.posonlyargs + given.args
    defaults = [None] * (len(named) - len(given.defaults)) + given.defaults
    pairs = [(a, d, False) for a, d in zip(named, defaults, strict=True)]
    pairs += [(a, d, True) for a, d in zip(given.kwonlyargs, given.kw_defaults, strict=True)]
    for arg, default, by_name in pairs:
        if arg.arg in {"self", "cls"}:
            continue
        entry: Part = {"n": arg.arg, "t": ast.unparse(arg.annotation) if arg.annotation else ""}
        if by_name:
            entry["kw"] = 1
        if default is not None:
            entry["d"] = ast.unparse(default)
        out.append(entry)
    return out


class CodeMap:
    """The folders, files, classes and functions, while the map is being made."""

    def __init__(self, repo: Repo) -> None:
        """Start with an empty map."""
        self.repo = repo
        self.parts: dict[str, Part] = {}
        self.symbols: dict[tuple[str, str], str] = {}
        self.trees: dict[str, ast.Module] = {}
        self.tests: dict[str, str] = {}
        self.papers: dict[str, str] = {}
        self.code = [f for f in repo.files if f.endswith(".py")]
        self.specs = {
            "" if f == "SPEC.md" else f.removesuffix("/SPEC.md"): f
            for f in repo.files
            if f == "SPEC.md" or f.endswith("/SPEC.md")
        }

    def add(self, key: str, kind: str, name: str, parent: str | None, **more: object) -> Part:
        """Add one part to the map, under its parent."""
        kept = {k: v for k, v in more.items() if v not in (None, "", [], {})}
        part: Part = {"id": key, "kind": kind, "name": name, "parent": parent, "inside": [], **kept}
        self.parts[key] = part
        if parent in self.parts:
            self.parts[parent]["inside"].append(key)
        return part

    @staticmethod
    def home_of(path: str) -> str:
        """The id of the folder a file lies in."""
        parent = str(P(path).parent)
        return "root" if parent == "." else f"f:{parent}"

    # ---- folders and papers

    def read_folders(self) -> None:
        """Every folder that holds a tracked file, with what its SPEC.md says."""
        found = {str(p) for f in self.repo.files for p in P(f).parents if str(p) != "."}
        for folder in sorted(found, key=lambda d: (d.count("/"), d)):
            text = self.repo.read(self.specs[folder]) if folder in self.specs else ""
            self.add(
                f"f:{folder}",
                "folder",
                P(folder).name,
                self.home_of(folder),
                path=folder,
                spec=self.specs.get(folder),
                says=self._purpose(text),
                level=row(text, "Level"),
                state=row(text, "State"),
                owns=section(text, "Owns"),
                never=section(text, "Must never"),
                may=links(text, "May use"),
                used=links(text, "Used by"),
                dept=department(folder),
            )

    @staticmethod
    def _purpose(text: str) -> str:
        for line in text.split("\n")[1:]:
            if line.strip() and not line.startswith(("|", "#", "---", ">")):
                return line.strip()
        return ""

    def read_papers(self) -> None:
        """Every other file."""
        for path in self.repo.files:
            if path.endswith(".py"):
                continue
            try:
                text = self.repo.read(path)
            except UnicodeDecodeError:
                text = ""
            title = re.search(r"^# (.+)$", text, re.M) if path.endswith(".md") else None
            self.add(
                f"p:{path}",
                "paper",
                P(path).name,
                self.home_of(path),
                file=path,
                line=1,
                end=text.count("\n") + 1,
                says=title[1] if title else "",
                dept=department(path),
                size=len(text),
            )
            whole = path.endswith("SPEC.md") or path == "CONSTITUTION.md"
            short = len(text) < LONGEST_PAPER and not path.startswith("LICENSES")
            self.papers[path] = text if whole or short else text[:CUT_PAPER] + "\n…"

    # ---- code

    def read_module(self, path: str) -> None:
        """One Python file, with its classes and functions."""
        source = self.repo.read(path)
        tree = self.trees[path] = ast.parse(source)
        test = P(path).name.startswith("test_") or "/tests/" in path
        more: Part = {"test": 1} if test else {"consts": self._constants(tree)}
        if test:
            self.tests[path] = source
        self.add(
            f"m:{path}",
            "testfile" if test else "module",
            P(path).name,
            self.home_of(path),
            file=path,
            line=1,
            end=source.count("\n") + 1,
            says=first_line(tree),
            dept=department(path),
            **more,
        )
        self._body(tree.body, path, f"m:{path}", "", test=test)

    def _body(
        self, body: list[ast.stmt], path: str, parent: str, owner: str, *, test: bool
    ) -> None:
        for node in body:
            if isinstance(node, FUNCTIONS):
                self._function(node, path, parent, owner, test=test)
            elif isinstance(node, ast.ClassDef):
                self._class(node, path, parent, owner, test=test)
            elif isinstance(node, ast.If) and not owner:
                self._body(node.body, path, parent, owner, test=test)

    @staticmethod
    def _constants(tree: ast.Module) -> list[Part]:
        out: list[Part] = []
        for node in tree.body:
            if not isinstance(node, ast.Assign | ast.AnnAssign) or node.value is None:
                continue
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                if isinstance(target, ast.Name) and re.fullmatch(r"_?[A-Z][A-Z0-9_]+", target.id):
                    value = ast.unparse(node.value)[:160]
                    out.append({"n": target.id, "v": value, "l": node.lineno})
        return out

    @staticmethod
    def _start(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) -> int:
        return min([node.lineno, *(x.lineno for x in node.decorator_list)])

    def _function(self, node, path: str, parent: str, owner: str, *, test: bool) -> None:
        name = f"{owner}.{node.name}" if owner else node.name
        key = self.symbols[path, name] = f"d:{path}#{name}"
        self.add(
            key,
            "test" if test and node.name.startswith("test_") else "function",
            node.name,
            parent,
            file=path,
            line=self._start(node),
            end=node.end_lineno,
            says=first_line(node),
            args=arguments(node),
            gives=ast.unparse(node.returns) if node.returns else "",
            owner=owner or None,
            dept=department(path),
            test=1 if test else None,
            deco=[ast.unparse(x) for x in node.decorator_list],
        )
        if not test:
            for inner in ast.walk(node):
                if inner is not node and isinstance(inner, FUNCTIONS):
                    self.symbols.setdefault((path, f"{name}.{inner.name}"), key)

    def _class(self, node: ast.ClassDef, path: str, parent: str, owner: str, *, test: bool) -> None:
        name = f"{owner}.{node.name}" if owner else node.name
        key = self.symbols[path, name] = f"c:{path}#{name}"
        self.add(
            key,
            "class",
            node.name,
            parent,
            file=path,
            line=self._start(node),
            end=node.end_lineno,
            says=first_line(node),
            bases=[ast.unparse(b) for b in node.bases],
            dept=department(path),
            test=1 if test else None,
            fields=self._fields(node),
        )
        inner = [x for x in node.body if isinstance(x, (*FUNCTIONS, ast.ClassDef))]
        self._body(inner, path, key, name, test=test)

    @staticmethod
    def _fields(node: ast.ClassDef) -> list[Part]:
        out: list[Part] = []
        for x in node.body:
            if isinstance(x, ast.AnnAssign) and isinstance(x.target, ast.Name):
                entry: Part = {"n": x.target.id, "t": ast.unparse(x.annotation), "l": x.lineno}
                if x.value is not None:
                    entry["d"] = ast.unparse(x.value)[:200]
                out.append(entry)
        return out
