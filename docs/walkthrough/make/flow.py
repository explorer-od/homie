"""The inner working of every function, read from the code, with its order kept and nothing summed up."""

import ast
import collections
import re

from docs.walkthrough.make.repo import Repo
from docs.walkthrough.make.sentences import told

LOCK = re.compile(r"lock|transaction|guard|semaphore|mutex", re.IGNORECASE)
TIME = re.compile(
    r"timeout|deadline|expires|_s\b|_seconds|wait_for|sleep|until|held", re.IGNORECASE
)
WAITS = re.compile(r"wait_for|\.sleep\(|\.wait\(|settimeout|timeout\(")
KEEPS = re.compile(r"self\.\w+(\.\w+)?\.(append|pop|clear|add|update|remove|discard|setdefault)\(")
SILENT = (ast.Pass, ast.Global, ast.Nonlocal, ast.Import, ast.ImportFrom, ast.Assert, ast.Delete)
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)

type Block = dict[str, object]


def short(text: str, length: int = 150) -> str:
    """One line of code, cut to fit a label."""
    return re.sub(r"\s+", " ", text)[:length]


class Function:
    """Turns the body of one function into blocks: conditions, loops, locks, error handling and plain steps."""

    def __init__(self, part: dict) -> None:
        """Remember which part each line calls."""
        self.known: dict[int, list[str]] = collections.defaultdict(list)
        for target, line in part.get("calls", []):
            self.known[line].append(target)

    def body(self, nodes: list[ast.stmt]) -> list[Block]:
        """The blocks of a list of statements."""
        return [block for node in nodes for block in self._one(node)]

    def _calls(self, node: ast.AST) -> list[str]:
        lines = range(node.lineno, (node.end_lineno or node.lineno) + 1)
        return list(dict.fromkeys(target for line in lines for target in self.known.get(line, [])))

    @staticmethod
    def _block(kind: str, node: ast.AST, text: str, **more: object) -> Block:
        kept = {name: value for name, value in more.items() if value}
        lines = [node.lineno, node.end_lineno]
        return {"k": kind, "t": short(text), "s": told(node), "l": lines, **kept}

    def _one(self, node: ast.stmt) -> list[Block]:
        if isinstance(node, SILENT):
            return []
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            return []
        for look in (self._branching, self._leaving):
            if (found := look(node)) is not None:
                return [found]
        return [self._step(node)]

    def _branching(self, node: ast.stmt) -> Block | None:
        make, body = self._block, self.body
        if isinstance(node, ast.If):
            inner = {"in": body(node.body), "else": body(node.orelse)}
            return make("if", node, ast.unparse(node.test), go=self._calls(node.test), **inner)
        if isinstance(node, ast.For | ast.AsyncFor):
            text = f"for each {ast.unparse(node.target)} in {ast.unparse(node.iter)}"
            inner = {"in": body(node.body), "else": body(node.orelse)}
            return make("loop", node, text, go=self._calls(node.iter), **inner)
        if isinstance(node, ast.While):
            test = ast.unparse(node.test)
            text = "again and again" if test == "True" else f"while {test}"
            return make("loop", node, text, go=self._calls(node.test), **{"in": body(node.body)})
        if isinstance(node, ast.With | ast.AsyncWith):
            text = ", ".join(ast.unparse(item.context_expr) for item in node.items)
            kind = "lock" if LOCK.search(text) else "clock" if TIME.search(text) else "with"
            go = [target for item in node.items for target in self._calls(item.context_expr)]
            return make(kind, node, text, go=go, **{"in": body(node.body)})
        if isinstance(node, ast.Try):
            return self._safety_net(node)
        if isinstance(node, ast.Match):
            inner = [block for case in node.cases for block in body(case.body)]
            return make("if", node, ast.unparse(node.subject), **{"in": inner})
        return None

    def _safety_net(self, node: ast.Try) -> Block:
        caught = [
            {
                "t": short(ast.unparse(handler.type)) if handler.type else "any error",
                "l": [handler.lineno, handler.end_lineno],
                "in": self.body(handler.body),
            }
            for handler in node.handlers
        ]
        inner = {"in": self.body(node.body) + self.body(node.orelse), "on": caught}
        end = self.body(node.finalbody)
        return self._block("try", node, "Try it, and be ready if it breaks", **inner, end=end)

    def _leaving(self, node: ast.stmt) -> Block | None:
        make, go = self._block, self._calls(node)
        if isinstance(node, ast.Return):
            return make("return", node, ast.unparse(node.value) if node.value else "nothing", go=go)
        if isinstance(node, ast.Raise):
            text = ast.unparse(node.exc) if node.exc else "the same error again"
            return make("raise", node, text, go=go)
        if isinstance(node, ast.Continue):
            return make("next", node, "go on with the next one")
        if isinstance(node, ast.Break):
            return make("next", node, "leave the loop")
        if isinstance(node, FUNCTIONS):
            return make("def", node, node.name, **{"in": self.body(node.body)})
        return make("def", node, node.name) if isinstance(node, ast.ClassDef) else None

    def _step(self, node: ast.stmt) -> Block:
        text, targets = ast.unparse(node), []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AugAssign | ast.AnnAssign):
            targets = [node.target]
        names = [ast.unparse(target) for target in targets]
        calls = any(isinstance(x, ast.Call) for x in ast.walk(node))
        if calls and WAITS.search(text):
            kind = "clock"
        elif any(name.startswith("self.") for name in names) or (calls and KEEPS.match(text)):
            kind = "state"
        else:
            kind = "call" if calls else "set"
        name = names[0][:50] if names else ""
        return self._block(kind, node, text, go=self._calls(node), name=name)


def _kept(tree: ast.Module, name: str) -> list[list[object]]:
    """What a class keeps in itself: self.x, where it is first set, and whether it is a lock."""
    found: dict[str, list[object]] = {}
    holders = [x for x in ast.walk(tree) if isinstance(x, ast.ClassDef) and x.name == name]
    for node in (x for holder in holders for x in ast.walk(holder)):
        if isinstance(node, ast.Assign):
            target, shown = node.targets[0], node.value
        elif isinstance(node, ast.AnnAssign):
            target, shown = node.target, node.annotation
        else:
            continue
        own = isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
        if own and target.value.id == "self" and target.attr not in found:
            lock = LOCK.search(target.attr) or "Lock(" in ast.unparse(node.value or target)
            text = short(ast.unparse(shown), 90)
            found[target.attr] = [target.attr, node.lineno, text, "lock" if lock else ""]
    return list(found.values())


def flow(repo: Repo, parts: dict[str, dict]) -> dict[str, object]:
    """The blocks of every function that is not a test, and what every class keeps."""
    own = [x for x in parts.values() if x["kind"] in {"function", "class"} and not x.get("test")]
    trees = {file: ast.parse(repo.read(file)) for file in sorted({x["file"] for x in own})}
    blocks: dict[str, list[Block]] = {}

    def go(body: list[ast.stmt], file: str, owner: str) -> None:
        for node in body:
            name = getattr(node, "name", "")
            full = f"{owner}.{name}" if owner else name
            if isinstance(node, FUNCTIONS):
                if part := parts.get(f"d:{file}#{full}"):
                    blocks[part["id"]] = Function(part).body(node.body)
            elif isinstance(node, ast.ClassDef):
                go(node.body, file, full)
            elif isinstance(node, ast.If) and not owner:
                go(node.body, file, owner)

    for file, tree in trees.items():
        go(tree.body, file, "")
    classes = [x for x in own if x["kind"] == "class"]
    keep = {x["id"]: found for x in classes if (found := _kept(trees[x["file"]], x["name"]))}
    return {"flow": blocks, "keep": keep}
