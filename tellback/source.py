"""Tells one function of the code: its first sentence, its lines, and its checks in words."""

import ast

from tellback.data import Data
from tellback.places import FUNCTIONS, Named
from tellback.reader import Reader
from tellback.sentences import holds, told
from tellback.values import first


class Source:
    """The functions that a run went through."""

    def __init__(self, reader: Reader) -> None:
        self.reader = reader
        self.code: dict[str, Data] = {}

    def function(self, file: str, name: str) -> Data:
        """A function: its first sentence, its lines, and its checks told in words."""
        key = f"{file}#{name}"
        if key not in self.code:
            node = self.locate(self.reader.trees[file], name.split("."))
            text = self.reader.text(file).splitlines()
            start, end = node.lineno, node.end_lineno or node.lineno
            checks = [
                {
                    "line": x.lineno,
                    "last": x.test.end_lineno,
                    "body": [x.body[0].lineno, x.body[-1].end_lineno],
                    "says": holds(x.test),
                    "why": self.comment(text, x),
                    "then": told(x.body[0]),
                }
                for x in ast.walk(node)
                if isinstance(x, ast.If)
            ]
            self.code[key] = {
                "says": first(ast.get_docstring(node)),
                "file": file,
                "start": start,
                "end": end,
                "checks": checks,
                "text": "\n".join(text[start - 1 : end]),
            }
        return self.code[key]

    @staticmethod
    def locate(tree: ast.AST, names: list[str]) -> Named:
        """The function with this name, inside its class or function."""
        *around, last = (n for n in names if n != "<locals>")

        def inner(at: ast.AST, name: str) -> Named:
            named = (x for x in ast.walk(at) if isinstance(x, (ast.ClassDef, *FUNCTIONS)))
            return next(x for x in named if x.name == name)

        for name in around:
            tree = inner(tree, name)
        return inner(tree, last)

    @staticmethod
    def comment(text: list[str], check: ast.If) -> str:
        """What a person wrote right above a check, beside it, or first under it."""
        end = check.test.end_lineno or check.lineno
        beside = text[end - 1].partition("  # ")[2]
        said = [beside] if beside else []
        for above in reversed(text[: check.lineno - 1]):
            if not above.strip().startswith("#"):
                break
            said.insert(0, above.strip().lstrip("# "))
        for under in [] if said else text[end:]:
            if not under.strip().startswith("#"):
                break
            said.append(under.strip().lstrip("# "))
        return " ".join(said)
