"""Tells one function of the code: its first sentence, its lines, and its checks in words."""

import ast

from tellback.sentences import holds, told
from tellback.values import first, labels

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


class PythonSource:
    """The functions that a run went through."""

    def __init__(self, reader) -> None:
        self.reader = reader
        self.code: dict[str, dict] = {}

    def function(self, file: str, name: str) -> dict:
        """A function: its first sentence, its lines, and its checks told in words."""
        key = f"{file}#{name}"
        if key not in self.code:
            node = self.locate(self.reader.adapter(file).trees[file], name.split("."))
            text = self.reader.text(file).splitlines()
            start, end = node.lineno, node.end_lineno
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


class PythonMetadata:
    """Read pytest metadata from Python syntax without importing project modules."""

    def __init__(self, reader, files):
        self.trees = {f: ast.parse(reader.text(f)) for f in files}
        self.source = PythonSource(reader)

    def purpose(self, folder):
        return self.doc((folder + "/__init__.py").removeprefix("./"))

    def doc(self, file):
        return ast.get_docstring(self.trees[file]) if file in self.trees else ""

    def is_test(self, path):
        name = path.rsplit("/", 1)[-1]
        return name.endswith(".py") and (name.startswith("test_") or name.endswith("_test.py"))

    def tests(self):
        for path in filter(self.is_test, self.trees):
            for node in self.trees[path].body:
                if isinstance(node, FUNCTIONS) and node.name.startswith("test_"):
                    info = labels(ast.get_docstring(node))
                    info["title"] = info["title"] or node.name[5:].replace("_", " ")
                    yield path, node.name, node.lineno, node.name.split("_")[1], info

    def scenarios(self):
        for file in filter(self.is_test, self.trees):
            info = labels(self.doc(file))
            if "scenario" in info:
                yield file, info

    @staticmethod
    def original(text):
        return labels(ast.get_docstring(ast.parse(text))) if text else {}

    def before(self, test: str) -> list[str]:
        """What was set up first, from the names of the fixtures."""
        file, name = test.split("::")
        node = PythonSource.locate(self.trees[file], [name.split("[")[0]])
        used = [a.arg for a in node.args.args]
        for mark in node.decorator_list:
            if isinstance(mark, ast.Call) and "usefixtures" in ast.unparse(mark.func):
                used += [a.value for a in mark.args if isinstance(a, ast.Constant)]
        out = []
        for one in used:
            try:
                out.append(
                    first(ast.get_docstring(PythonSource.locate(self.trees[file], [one])))
                    or one.replace("_", " ")
                )
            except StopIteration:
                continue
        return out
