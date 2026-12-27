"""Reads a checkout into parts, rules, message formats and tests."""

import ast
import json
import posixpath
import re
import subprocess
from collections import defaultdict
from pathlib import Path

from tellback.data import Data
from tellback.values import labels as told

HEADERS = ("SPEC.md", "README.md")
CODE = {".py", ".ts", ".tsx", ".js", ".c", ".h", ".go", ".rs", ".java", ".rb", ".sh", ".cpp"}
ONE_PART = {"docs", "doc", "examples", "scripts", "test", "tests"}
"""Folders whose inner folders are no parts of their own, unless they have a document."""
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
FAKE = re.compile(r"monkeypatch|mock|fake|stub|dummy|pretend|scripted", re.IGNORECASE)
"""Names that a test gives to what it puts in the place of something real."""


def git(root: Path, *args: str) -> str:
    """What git says about this checkout, or nothing where git has nothing to say."""
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)  # noqa: S603, S607
    return done.stdout.decode()


def names(root: Path) -> list[str]:
    """Every file of the project that git knows or doesn't ignore, without what Python compiled."""
    found = git(root, "ls-files", "-z", "-co", "--exclude-standard").split("\0")
    return sorted(n for n in found if n and "__pycache__/" not in n and (root / n).is_file())


def plain(name: str) -> str:
    """A name with only its letters and digits, so GATE-4 and gate4 meet."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def sentence(text: str | None) -> str:
    """The first sentence, without Markdown."""
    text = re.sub(r"!?\[([^\]]*)\](\([^)]*\))?", r"\1", text or "")
    text = re.sub(r"\s+", " ", text.replace("**", "").replace("`", "")).strip()
    return re.split(r"(?<=[.!?])\s+(?=[A-Z“\"])", text)[0]


class Reader:
    """One checkout, read once."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.files = names(root)
        self.trees = {f: ast.parse(self.text(f)) for f in self.files if f.endswith(".py")}
        self.homes: dict[str, str] = {}
        self.folders = self.find_folders()

    def text(self, path: str) -> str:
        """The text of one file."""
        return (self.root / path).read_text(encoding="utf-8", errors="replace")

    # ---- parts

    def find_folders(self) -> dict[str, list[str]]:
        """The files of each part. A part is a folder with a document of its own, or with code."""
        told = {posixpath.dirname(f) or "." for f in self.files if posixpath.basename(f) in HEADERS}
        found: dict[str, list[str]] = defaultdict(list)
        for path in self.files:
            if posixpath.basename(path) not in HEADERS and Path(path).suffix not in CODE:
                continue
            folder = home = posixpath.dirname(path) or "."
            while home and home not in told:
                home = posixpath.dirname(home)
            first = folder.split("/")[0]
            self.homes[folder] = home or (first if first in ONE_PART else folder)
            found[self.homes[folder]].append(path)
        return found

    def folder_of(self, path: str) -> str:
        """The part that a file belongs to."""
        folder = posixpath.dirname(path) or "."
        return self.homes.get(folder, folder)

    def header(self, folder: str) -> str:
        """The document of a part, or nothing."""
        order = HEADERS if folder != "." else HEADERS[::-1]
        paths = (posixpath.join(folder, h).removeprefix("./") for h in order)
        return next((p for p in paths if p in self.files), "")

    def purpose(self, folder: str) -> str:
        """What a part is for: the first sentence of its document, or of its package."""
        path = self.header(folder)
        blocks = re.split(r"\n\s*\n", self.text(path)) if path else []
        for block in blocks:
            if re.match(r"[A-Za-z“\"*`]", block) and not re.search(
                r"^[=-]{3,}$", block, re.MULTILINE
            ):
                return sentence(block)
        start = posixpath.join(folder, "__init__.py").removeprefix("./")
        return sentence(ast.get_docstring(self.trees[start])) if start in self.trees else ""

    def code(self, folder: str) -> list[str]:
        """The files of a part that hold code, tests and empty files left out."""
        files = (p for p in self.folders[folder] if Path(p).suffix in CODE and not self.is_test(p))
        return [p for p in files if self.text(p).strip()]

    # ---- rules, tests, messages

    def is_test(self, path: str) -> bool:
        """Whether a file holds tests."""
        name = posixpath.basename(path)
        return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))

    def rules(self) -> list[Data]:
        """Rows of any table whose first column is called Rule, in a part's own document."""
        out = []
        for folder in sorted(self.folders):
            table = False
            path = self.header(folder)
            for number, line in enumerate(self.text(path).splitlines() if path else [], 1):
                cells = [c.strip() for c in line.strip("|").split("|")] if line[:1] == "|" else []
                if not cells or cells[0].lower() == "rule":
                    table = bool(cells)
                elif table and re.fullmatch(r"[A-Z]+-\d+", cells[0]):
                    row = {"id": cells[0], "part": folder, "says": cells[1]}
                    out.append({**row, "file": path, "line": number, "tests": 0})
        return out

    def tests(self, rules: list[Data]) -> list[Data]:
        """Every test, with the rule that its name begins with. It counts itself at that rule."""
        known, out = {plain(r["id"]): r for r in rules}, []
        for path in filter(self.is_test, self.trees):
            for node in ast.walk(self.trees[path]):
                if not isinstance(node, FUNCTIONS) or not node.name.startswith("test_"):
                    continue
                rule = known.get(node.name.split("_")[1])
                if rule:
                    rule["tests"] += 1
                says = sentence(ast.get_docstring(node)) or node.name[5:].replace("_", " ")
                start = min([node.lineno, *(d.lineno for d in node.decorator_list)])
                out.append({"id": f"{path}::{node.name}", "line": node.lineno,
                            "span": [start, node.end_lineno],
                            "rule": rule["id"] if rule else None, "says": says})  # fmt: skip
        return out

    def before(self, path: str, labels: dict[str, str]) -> dict[str, str]:
        """The labels of a file that read differently in the last commit."""
        old = git(self.root, "show", f"HEAD:{path}")
        try:
            was = told(ast.get_docstring(ast.parse(old))) if old else {}
        except SyntaxError:
            return {}
        return {k: v for k, v in was.items() if v != labels.get(k)}

    def contracts(self) -> list[Data]:
        """Message formats written as JSON Schema, with what each field means."""
        out = []
        for path in (f for f in self.files if f.endswith(".schema.json")):
            schema = json.loads(self.text(path))
            name = posixpath.basename(path).removesuffix(".schema.json")
            shown = [f for f in self.files if posixpath.basename(posixpath.dirname(f)) == name]
            out.append(
                {
                    "id": name,
                    "file": path,
                    "says": sentence(schema.get("description")),
                    "needed": schema.get("required", []),
                    "properties": schema.get("properties", {}),
                    "examples": [{"file": f, "text": self.text(f)} for f in shown],
                }
            )
        return out

    def types(self) -> dict[str, Data]:
        """Every class in the code, by name, with the fields that it declares."""
        out = {}
        for path, tree in self.trees.items():
            for node in tree.body if not self.is_test(path) else []:
                if isinstance(node, ast.ClassDef):
                    own = [x for x in node.body if isinstance(x, ast.AnnAssign)]
                    fields = {ast.unparse(x.target): ast.unparse(x.annotation) for x in own}
                    says = sentence(ast.get_docstring(node))
                    out[node.name] = {
                        "file": path,
                        "line": node.lineno,
                        "says": says,
                        "fields": fields,
                    }
        return out
