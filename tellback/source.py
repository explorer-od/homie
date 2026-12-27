"""Tells one function of the code: its first sentence, its lines, and its checks in words."""

import ast

from tellback.reader import FUNCTIONS, Reader
from tellback.sentences import holds, told
from tellback.values import first


class Source:
    """The functions that a run went through."""

    def __init__(self, reader: Reader, own: dict[str, dict] | None = None) -> None:
        self.reader, self.own = reader, own or {}
        self.code: dict[str, dict] = {}

    def function(self, file: str, name: str) -> dict:
        """A function: its first sentence, its lines, and its checks told in words."""
        key = f"{file}#{name}"
        if key not in self.code:
            node, own = (
                self.locate(self.reader.trees[file], name.split(".")),
                self.own.get(file, {}),
            )
            plain = name.replace("<locals>.", "")
            text = self.reader.text(file).splitlines()
            start, end = node.lineno, node.end_lineno
            checks = [
                {
                    "line": x.lineno,
                    "last": x.test.end_lineno,
                    "body": [x.body[0].lineno, x.body[-1].end_lineno],
                    "says": holds(x.test),
                    "why": own.get(f"{plain} if {ast.unparse(x.test)}") or self.comment(text, x),
                    "then": told(x.body[0]),
                }
                for x in ast.walk(node)
                if isinstance(x, ast.If)
            ]
            self.code[key] = {
                "says": own.get(plain) or first(ast.get_docstring(node)),
                "file": file,
                "start": start,
                "end": end,
                "checks": checks,
                "text": "\n".join(text[start - 1 : end]),
            }
        return self.code[key]

    def lost(self) -> list[str]:
        """The lines of .tellback/says.toml whose file, function or check is gone."""
        out = []
        for file, lines in self.own.items():
            for key in lines.keys() - {"name", "job"} if file in self.reader.trees else [""]:
                name, _, check = key.partition(" if ")
                try:
                    node = self.locate(self.reader.trees[file], name.split("."))
                    tests = {ast.unparse(x.test) for x in ast.walk(node) if isinstance(x, ast.If)}
                    fits = not check or check in tests
                except (KeyError, StopIteration):
                    fits = False
                if not fits:
                    out.append(f".tellback/says.toml: “{key or file}” isn't in {file} any more")
        return sorted(out)

    @staticmethod
    def locate(tree: ast.AST, names: list[str]) -> ast.AST:
        """The function with this name, inside its class or function."""
        at = tree
        for name in (n for n in names if n != "<locals>"):
            at = next(
                x
                for x in ast.walk(at)
                if isinstance(x, (ast.ClassDef, *FUNCTIONS)) and x.name == name
            )
        return at

    @staticmethod
    def comment(text: list[str], check: ast.If) -> str:
        """What a person wrote right above a check, beside it, or first under it."""
        beside = text[check.test.end_lineno - 1].partition("  # ")[2]
        said = [beside] if beside else []
        for above in reversed(text[: check.lineno - 1]):
            if not above.strip().startswith("#"):
                break
            said.insert(0, above.strip().lstrip("# "))
        for under in [] if said else text[check.test.end_lineno :]:
            if not under.strip().startswith("#"):
                break
            said.append(under.strip().lstrip("# "))
        return " ".join(said)
