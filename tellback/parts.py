"""Reads what a project is made of: its areas, its parts, and the named files inside a part."""

import ast
import posixpath
import re
import tomllib
from collections.abc import Iterator
from pathlib import Path

from tellback.reader import Reader
from tellback.values import first


class Parts:
    """The parts of a project, each with what its own document says about it."""

    def __init__(self, root: Path) -> None:
        self.root, self.reader = root, Reader(root)
        self.areas = self.table(".tellback/areas.toml")
        self.types = self.table(".tellback/types.toml")
        self.says = self.table(".tellback/says.toml")
        self.contracts = self.messages()
        self.stations = {s["id"]: s for s in self.find_stations()}

    def messages(self) -> dict[str, dict]:
        """The message formats, by the name their type has in the code."""
        out = {}
        for one in self.reader.contracts():
            word = one["id"].rsplit(".", 2)[-2]
            out[word[0].upper() + word[1:]] = {
                **one,
                "type": word[0].upper() + word[1:],
                "format": one["id"].rsplit(".", 1)[0] + "/" + one["id"].rsplit(".", 1)[1],
            }
        return out

    def table(self, path: str) -> dict:
        """One of the tables in .tellback, or nothing if the project has none."""
        file = self.root / path
        return tomllib.loads(file.read_text(encoding="utf-8")) if file.is_file() else {}

    def about(self, path: str) -> dict[str, object]:
        """What a part's own document says: its table, its limits, and what happens on a fault."""
        text = self.reader.text(path) if path else ""
        rows = dict(
            re.findall(r"^\| (Name|Without it|Runs|State) \| (.+?) \|$", text, re.MULTILINE)
        )
        never = re.search(r"^## Must never\n+((?:- .*\n?)+)", text, re.MULTILINE)
        wrong = re.search(
            r"^## When things go wrong\n+\|.*\n\|.*\n((?:\|.*\n?)+)", text, re.MULTILINE
        )
        cells = [
            [c.strip() for c in row.strip("|").split("|")]
            for row in (wrong[1] if wrong else "").splitlines()
        ]
        return {
            "name": rows.get("Name", ""),
            "state": rows.get("State", ""),
            "without": rows.get("Without it", ""),
            "runs": posixpath.normpath(
                posixpath.join(posixpath.dirname(path), posixpath.dirname(link[1]))
            )
            if (link := re.search(r"\((.+?)\)", rows.get("Runs", "")))
            else "",
            "doc": path,
            "lines": {
                name: next(
                    (n for n, x in enumerate(text.splitlines(), 1) if x.startswith(start)), 0
                )
                for name, start in {
                    "without": "| Without it |",
                    "never": "## Must never",
                    "wrong": "## When things go wrong",
                }.items()
            },
            "never": [
                x[2:].strip()
                for x in (never[1] if never else "").splitlines()
                if x.startswith("- ")
            ],
            "wrong": [{"if": c[0], "then": " ".join(c[1:])} for c in cells if len(c) > 1],
        }

    def area(self, folder: str) -> str:
        """The area whose folder list names this folder, or the nearest folder above it."""
        at = folder
        while at:
            for name, area in self.areas.items():
                if at in area["folders"]:
                    return name
            at = posixpath.dirname(at)
        return next((n for n, a in self.areas.items() if "." in a["folders"]), "")

    def find_stations(self) -> Iterator[dict]:
        """Every part, and every file inside a part that has a name of its own."""
        rules = self.reader.rules()
        self.tests = self.reader.tests(rules)
        for folder in sorted(self.reader.folders):
            told, files = self.about(self.reader.header(folder)), self.reader.code(folder)
            name = told["name"] or folder.rsplit("/", 1)[-1].capitalize()
            yield {
                **told,
                "id": folder,
                "name": name,
                "area": self.area(folder),
                "job": self.reader.purpose(folder),
                "built": bool(files) or "not built" not in told["state"],
                "rules": [r for r in rules if r["part"] == folder],
                "files": files,
            }
            for file in files:
                called, job = self.called(file)
                if called and len(files) > 1 and name.lower() not in called.lower():
                    own = {"id": file, "name": called, "job": job, "built": True, "files": [file]}
                    yield {**self.about(""), "area": self.area(folder), "rules": [], **own}

    def called(self, file: str) -> tuple[str, str]:
        """The plain name and the job of one file, from .tellback/says.toml or its first text."""
        told = self.says.get(file, {})
        if "name" in told:
            return told["name"], told.get("job", "")
        doc = ast.get_docstring(self.reader.trees[file]) if file.endswith(".py") else ""
        named = re.match(r"([A-Z][a-z]+(?: [a-z]+){0,2}): (.+)", first(doc))
        return (named[1], named[2][0].upper() + named[2][1:]) if named else ("", "")

    def station(self, file: str) -> str:
        """Where a call into this file belongs: the named file itself, or its part."""
        return file if file in self.stations else self.reader.folder_of(file)
