"""Who calls whom, read from the code.

A name is followed through the imports. A method is followed by its name, if few classes have it, so a call that
only shows itself while homie runs can be missing here. The recorded runs show those.
"""

import ast
import collections
import re

from docs.walkthrough.make.repo import Repo

COMMON = set(
    """get items append pop add read close start run call now keys values update strip split join write execute
    commit send remove burst plan stop take drop note""".split()
)
FEW = 4
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
LOGS = re.compile(r"(^|\.)(log_line|_log|log_event|_record_event|_audit|log)$")


def letters(text: str) -> str:
    """A name without anything but small letters, to compare a variable with a class."""
    return re.sub(r"[^a-z]", "", text.lower())


class Calls:
    """Joins the parts of the atlas: calls, raises, catches, uses, loops with a safety net, and log lines."""

    def __init__(self, repo: Repo, parts: dict, symbols: dict, trees: dict) -> None:
        """Keep the map, and list the methods by name."""
        self.repo, self.parts, self.symbols, self.trees = repo, parts, symbols, trees
        self.methods: dict[str, list[str]] = collections.defaultdict(list)
        for (_, name), key in symbols.items():
            part = parts[key]
            if (
                "." in name
                and not part.get("test")
                and part["kind"] == "function"
                and part.get("owner")
            ):
                self.methods[name.split(".")[-1]].append(key)

    def join(self) -> None:
        """Read every module, then write the other direction of each connection."""
        for path, tree in self.trees.items():
            names = self._names(tree)
            modules = {f"m:{target[1]}" for target in names.values() if target[1] != path}
            if known := sorted(modules & self.parts.keys()):
                self.parts[f"m:{path}"]["imports"] = known
            self._body(tree.body, path, names, "")
        for part in list(self.parts.values()):
            self._backwards(part)
        for part in self.parts.values():
            for key in ("tests", "callers", "raised", "caught", "usedby"):
                if key in part:
                    part[key] = list(dict.fromkeys(part[key]))

    def _names(self, tree: ast.Module) -> dict[str, tuple[str, ...]]:
        out: dict[str, tuple[str, ...]] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                base = node.module.replace(".", "/")
                path = f"{base}.py" if self.repo.has(f"{base}.py") else f"{base}/__init__.py"
                for name in node.names:
                    inner = f"{base}/{name.name}.py"
                    target = ("m", inner) if self.repo.has(inner) else ("s", path, name.name)
                    out[name.asname or name.name] = target
            elif isinstance(node, ast.Import):
                for name in node.names:
                    path = name.name.replace(".", "/") + ".py"
                    if self.repo.has(path):
                        out[name.asname or name.name.split(".")[0]] = ("m", path)
        return out

    def _body(self, body: list[ast.stmt], path: str, names: dict, owner: str) -> None:
        for node in body:
            name = getattr(node, "name", "")
            full = f"{owner}.{name}" if owner else name
            if isinstance(node, FUNCTIONS):
                self._function(node, self.symbols[path, full], (names, path, owner))
            elif isinstance(node, ast.ClassDef):
                self._body(node.body, path, names, full)
            elif isinstance(node, ast.If) and not owner:
                self._body(node.body, path, names, owner)

    def _resolve(self, at: tuple[dict, str, str], node: ast.AST) -> list[str]:
        names, path, owner = at
        if isinstance(node, ast.Name):
            if (path, node.id) in self.symbols:
                return [self.symbols[path, node.id]]
            target = names.get(node.id)
            if target and target[0] == "s" and target[1:] in self.symbols:
                return [self.symbols[target[1:]]]
            return (
                [f"m:{target[1]}"]
                if target and target[0] == "m" and f"m:{target[1]}" in self.parts
                else []
            )
        if not isinstance(node, ast.Attribute):
            return []
        if isinstance(node.value, ast.Name):
            holder = node.value.id
            if (
                holder in {"self", "cls"}
                and owner
                and (path, f"{owner}.{node.attr}") in self.symbols
            ):
                return [self.symbols[path, f"{owner}.{node.attr}"]]
            target = names.get(holder)
            if target:
                full = node.attr if target[0] == "m" else f"{target[2]}.{node.attr}"
                if (target[1], full) in self.symbols:
                    return [self.symbols[target[1], full]]
        return self._by_method_name(node)

    def _by_method_name(self, node: ast.Attribute) -> list[str]:
        found = self.methods.get(node.attr, [])
        spoken = ast.unparse(node.value).lower()
        last = letters(spoken.split(".")[-1])

        def fits(key: str) -> bool:
            owner = self.parts[key]["owner"].lower()
            return owner.strip("_") in letters(spoken) + "x" or last in owner

        same = [key for key in found if fits(key)]
        if same and last not in {"self", ""}:
            return same[:FEW]
        return found[:FEW] if 0 < len(found) <= FEW and node.attr not in COMMON else []

    def _function(self, node: ast.AST, key: str, at: tuple[dict, str, str]) -> None:
        calls, raises, catches, uses, loops, logs = [], [], [], [], [], []

        def error(of: ast.AST) -> str:
            found = self._resolve(at, of)
            return found[0] if found else ast.unparse(of)[:40]

        for x in ast.walk(node):
            if isinstance(x, ast.Call):
                calls += [(target, x.lineno) for target in self._resolve(at, x.func)]
                spoken = ast.unparse(x.func)
                if LOGS.search(spoken) or "stdout.write" in spoken:
                    logs.append(x.lineno)
            elif isinstance(x, ast.Raise) and x.exc is not None:
                raises.append(
                    (error(x.exc.func if isinstance(x.exc, ast.Call) else x.exc), x.lineno)
                )
            elif isinstance(x, ast.ExceptHandler) and x.type is not None:
                for kind in x.type.elts if isinstance(x.type, ast.Tuple) else [x.type]:
                    catches.append(
                        (error(kind.value if isinstance(kind, ast.Starred) else kind), x.lineno)
                    )
            elif isinstance(x, ast.For | ast.While) and any(
                isinstance(y, ast.Try) for y in ast.walk(x)
            ):
                loops.append(
                    [x.lineno, ast.unparse(x.iter if isinstance(x, ast.For) else x.test)[:60]]
                )
            elif isinstance(x, ast.Name):
                uses += [target for target in self._resolve(at, x) if target != key]
        first: dict[str, int] = {}
        for target, line in calls:
            first.setdefault(target, line)
        found = {
            "calls": [[target, line] for target, line in first.items() if target != key],
            "raises": [list(x) for x in dict.fromkeys(raises)],
            "catches": [list(x) for x in dict.fromkeys(catches)],
            "uses": sorted(set(uses) - first.keys()),
            "loops": loops,
            "logs": logs,
        }
        self.parts[key].update({name: value for name, value in found.items() if value})

    def _backwards(self, part: dict) -> None:
        def tell(key: str, name: str) -> None:
            if key in self.parts:
                self.parts[key].setdefault(name, []).append(part["id"])

        test = part.get("test")
        for target, _ in part.get("calls", []):
            tell(target, "tests" if test else "callers")
        for target in part.get("uses", []):
            tell(target, "tests" if test else "usedby")
        if not test:
            for target, _ in part.get("raises", []):
                tell(target, "raised")
            for target, _ in part.get("catches", []):
                tell(target, "caught")
