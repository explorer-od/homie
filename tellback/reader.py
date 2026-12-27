"""Reads a checkout into parts, rules, message formats and tests."""

import json
import posixpath
import re
import subprocess
import tomllib
from collections import defaultdict
from pathlib import Path

from tellback.python_adapter import PythonMetadata

ADAPTERS = {"python": PythonMetadata}
HEADERS = ("SPEC.md", "README.md")
CODE = {".py", ".ts", ".tsx", ".js", ".c", ".h", ".go", ".rs", ".java", ".rb", ".sh", ".cpp"}
ONE_PART = {"docs", "doc", "examples", "scripts", "test", "tests"}
"""Folders whose inner folders are no parts of their own, unless they have a document."""


def git(root: Path, *args: str) -> str:
    """What git says about this checkout, or nothing where git has nothing to say."""
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)  # noqa: S603, S607
    return done.stdout.decode()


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
        names = git(root, "ls-files", "-z", "-co", "--exclude-standard").split("\0")
        self.files = sorted(n for n in names if n and (root / n).is_file())
        config = ".tellback/languages.toml"
        self.languages = (
            tomllib.loads(self.text(config))
            if config in self.files
            else {"python": {"files": [".py"], "record": "python -m tellback.record . {tests}"}}
        )
        self.extensions = CODE | {ext for item in self.languages.values() for ext in item["files"]}
        self.adapters = {}
        for name, language in self.languages.items():
            adapter_name = language.get("adapter", name if name == "python" else "metadata")
            if adapter_name == "metadata":
                continue
            if adapter_name not in ADAPTERS:
                raise ValueError(f"Unknown metadata adapter: {adapter_name}")
            files = [f for f in self.files if Path(f).suffix in language["files"]]
            adapter = ADAPTERS[adapter_name](self, files)
            for ext in language["files"]:
                self.adapters[ext] = adapter
        self.metadata = ".tellback/scenarios.toml"
        scenarios = (
            tomllib.loads(self.text(self.metadata)).get("scenario", [])
            if self.metadata in self.files
            else []
        )
        self.external = {x["file"]: x for x in scenarios}
        self.scenarios = {
            file: info for adapter in self.unique_adapters() for file, info in adapter.scenarios()
        }
        for path, info in self.external.items():
            if path not in self.files or not info.get("tests"):
                raise ValueError(f"Scenario requires a test file and test names: {path}")
            self.scenarios[path] = info
        self.descriptions = {}
        self.homes: dict[str, str] = {}
        self.folders = self.find_folders()

    def adapter(self, path):
        return self.adapters.get(Path(path).suffix)

    def unique_adapters(self):
        return list(dict.fromkeys(self.adapters.values()))

    def text(self, path: str) -> str:
        """The text of one file."""
        return (self.root / path).read_text(encoding="utf-8", errors="replace")

    # ---- parts

    def find_folders(self) -> dict[str, list[str]]:
        """The files of each part. A part is a folder with a document of its own, or with code."""
        told = {posixpath.dirname(f) or "." for f in self.files if posixpath.basename(f) in HEADERS}
        found: dict[str, list[str]] = defaultdict(list)
        for path in self.files:
            if posixpath.basename(path) not in HEADERS and Path(path).suffix not in self.extensions:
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
        return next(
            (
                sentence(text)
                for adapter in self.unique_adapters()
                if (text := adapter.purpose(folder))
            ),
            "",
        )

    def code(self, folder: str) -> list[str]:
        """The files of a part that hold code, tests and empty files left out."""
        files = (
            p
            for p in self.folders[folder]
            if Path(p).suffix in self.extensions and not self.is_test(p)
        )
        return [p for p in files if self.text(p).strip()]

    # ---- rules, tests, messages

    def is_test(self, path: str) -> bool:
        """Whether a file holds tests."""
        return path in self.external or bool(
            self.adapter(path) and self.adapter(path).is_test(path)
        )

    def original(self, path):
        if path in self.external:
            old = tomllib.loads(git(self.root, "show", f"HEAD:{self.metadata}"))
            return next((s for s in old.get("scenario", []) if s["file"] == path), {})
        return self.adapter(path).original(git(self.root, "show", f"HEAD:{path}"))

    def before(self, test):
        path = test.split("::")[0]
        if path in self.external:
            return self.descriptions[test].get("before", [])
        return self.adapter(path).before(test)

    def rules(self) -> list[dict]:
        """Rows of any table whose first column is called Rule, in a part's own document."""
        out = []
        for folder in sorted(self.folders):
            table = False
            path = self.header(folder)
            for line in self.text(path).splitlines() if path else []:
                cells = [c.strip() for c in line.strip("|").split("|")] if line[:1] == "|" else []
                if not cells or cells[0].lower() == "rule":
                    table = bool(cells)
                elif table and re.fullmatch(r"[A-Z]+-\d+", cells[0]):
                    out.append({"id": cells[0], "part": folder, "says": cells[1], "tests": 0})
        return out

    def tests(self, rules: list[dict]) -> list[dict]:
        """Every test, with the rule that its name begins with. It counts itself at that rule."""
        known, out = {plain(r["id"]): r for r in rules}, []
        cases = [
            case
            for adapter in self.unique_adapters()
            for case in adapter.tests()
            if case[0] not in self.external
        ]
        for path, meta in self.external.items():
            for test in meta["tests"]:
                cases.append((path, test["name"], test.get("line", 1), test.get("rule", ""), test))
        for path, name, line, rule_id, info in cases:
            rule = known.get(plain(rule_id))
            if rule:
                rule["tests"] += 1
            ident = f"{path}::{name}"
            self.descriptions[ident] = info
            out.append(
                {
                    "id": ident,
                    "line": line,
                    "rule": rule["id"] if rule else None,
                    "says": info["title"],
                }
            )
        return out

    def contracts(self) -> list[dict]:
        """Message formats written as JSON Schema, with what each field means."""
        out = []
        for path in (f for f in self.files if f.endswith(".schema.json")):
            schema = json.loads(self.text(path))
            needed = schema.get("required", [])
            fields = [
                {"name": n, "needed": n in needed, "says": sentence(f.get("description"))}
                for n, f in schema.get("properties", {}).items()
            ]
            name = posixpath.basename(path).removesuffix(".schema.json")
            says = sentence(schema.get("description"))
            out.append(
                {
                    "id": name,
                    "file": path,
                    "says": says,
                    "fields": fields,
                    "type": schema.get("title", name),
                    "format": schema.get("$id", name),
                }
            )
        return out
