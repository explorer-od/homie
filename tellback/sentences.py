"""Says in a plain sentence what one statement of Python does."""

import ast
import re

LONGEST = 160
UNSAID = "a value worked out in the code"
COMPARED: dict[type[ast.cmpop], str] = {
    ast.Eq: "is",
    ast.NotEq: "is not",
    ast.Lt: "is less than",
    ast.LtE: "is at most",
    ast.Gt: "is more than",
    ast.GtE: "is at least",
    ast.Is: "is",
    ast.IsNot: "is not",
    ast.In: "is in",
    ast.NotIn: "is not in",
}
SUMS: dict[type[ast.operator], str] = {
    ast.Add: "plus",
    ast.Sub: "minus",
    ast.Mult: "times",
    ast.Div: "divided by",
    ast.FloorDiv: "divided by",
    ast.Mod: "modulo",
    ast.BitOr: "with",
}
LOCK = re.compile(r"lock|transaction|guard|semaphore|mutex", re.IGNORECASE)


def plain(name: str) -> str:
    """A name of the code as words."""
    apart = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name.strip("_"))
    return apart.replace("_", " ").strip() or "it"


def _literal(node: ast.AST | None) -> str:
    """A value that is written in the code itself."""
    match node:
        case None | ast.Constant(value=None):
            return "nothing"
        case ast.Constant(value=bool() as x):
            return "yes" if x else "no"
        case ast.Constant(value=str() as x):
            return f"“{x}”" if x else "an empty text"
        case ast.Constant(value=x):
            return "a fixed value" if isinstance(x, bytes) else str(x)
        case _:
            return ""


def _name(node: ast.AST | None) -> str:
    """Something that has a name."""
    match node:
        case ast.Name(id=x) | ast.Attribute(value=ast.Name(id="self"), attr=x):
            return plain(x)
        case ast.Attribute(value=ast.Name() as owner, attr=x):
            return f"the {value(owner)}'s {plain(x)}"
        case ast.Attribute(attr=x):
            return plain(x)
        case ast.Subscript(value=owner, slice=ast.Constant(value=str() as key)):
            return f"{plain(key)} from {value(owner)}"
        case _:
            return ""


def _many(node: ast.AST | None) -> str:
    """A list, a table, or a text made of several things."""
    match node:
        case ast.List(elts=[]) | ast.Tuple(elts=[]):
            return "an empty list"
        case ast.Dict(keys=[]):
            return "an empty table"
        case ast.JoinedStr():
            return "a text put together from values"
        case ast.List() | ast.Tuple() | ast.Set() | ast.ListComp() | ast.GeneratorExp():
            return "a list of values"
        case ast.Dict() | ast.DictComp() | ast.SetComp():
            return "a table of values"
        case _:
            return ""


def _worked_out(node: ast.AST | None) -> str:
    """Something that is made from other values."""
    match node:
        case ast.BinOp(left=left, op=op, right=right) if type(op) in SUMS:
            said = f"{value(left)} {SUMS[type(op)]} {value(right)}"
        case ast.Call():
            said = _called(node)
        case ast.BoolOp(op=ast.Or(), values=[first, *_, last]):
            said = f"{value(first)}, or {value(last)} if that is empty"
        case ast.Compare() | ast.BoolOp() | ast.UnaryOp(op=ast.Not()):
            said = f"whether {holds(node)}"
        case ast.Await(value=x) | ast.Starred(value=x) | ast.NamedExpr(value=x):
            said = value(x)
        case ast.IfExp(body=yes, orelse=no):
            said = f"{value(yes)} or {value(no)}"
        case _:
            said = ""
    return said


def value(node: ast.AST | None) -> str:
    """A value in words, or a general phrase if the words would not help."""
    return _literal(node) or _name(node) or _many(node) or _worked_out(node) or UNSAID


def called_name(node: ast.Call) -> str:
    """The name of what is called, as words."""
    match node.func:
        case ast.Name(id=x) | ast.Attribute(attr=x):
            return plain(x)
        case _:
            return "a function"


def _known(node: ast.Call) -> str:
    """What a common method of Python gives, in words."""
    match node:
        case ast.Call(func=ast.Attribute(value=x, attr="strip" | "rstrip" | "lstrip")):
            said = f"{value(x)} without the spaces round it"
        case ast.Call(func=ast.Attribute(value=x, attr="lower" | "casefold")):
            said = f"{value(x)} in small letters"
        case ast.Call(func=ast.Attribute(value=x, attr="copy" | "encode" | "decode")):
            said = value(x)
        case ast.Call(func=ast.Attribute(attr="join"), args=[x]):
            said = f"{value(x)} joined into one text"
        case ast.Call(func=ast.Attribute(value=x, attr="get"), args=[key, *_]):
            said = f"{value(key)} from {value(x)}"
        case ast.Call(func=ast.Name(id="max" | "min" as which)):
            said = f"the {'largest' if which == 'max' else 'smallest'} of some values"
        case ast.Call(func=ast.Name(id="any" | "all" as which)):
            said = f"whether {which} of them fit"
        case _:
            said = ""
    return said


def _called(node: ast.Call) -> str:
    if known := _known(node):
        return known
    name, args = called_name(node), node.args
    if name == "len" and args:
        return f"the number of {value(args[0])}"
    if name in {"str", "int", "float", "list", "tuple", "sorted", "bool", "cast"} and args:
        return value(args[-1])
    if isinstance(node.func, ast.Name) and node.func.id[:1].isupper():
        return f"a new {name}"
    return f"the result of {name}"


def _compared(left: str, op: ast.cmpop, node: ast.AST) -> str:
    if isinstance(node, ast.Constant) and node.value is None:
        return f"{left} is missing" if isinstance(op, ast.Is | ast.Eq) else f"{left} is there"
    if isinstance(node, ast.Tuple | ast.Set | ast.List) and isinstance(op, ast.In | ast.NotIn):
        some = ", ".join(value(x) for x in node.elts[:4])
        return f"{left} {'is' if isinstance(op, ast.In) else 'is not'} one of {some}"
    return f"{left} {COMPARED[type(op)]} {value(node)}"


def _not(node: ast.AST) -> str:
    """That something is not so."""
    match node:
        case ast.Name() | ast.Attribute():
            return f"{value(node)} is empty or missing"
        case ast.Call(func=ast.Name(id="isinstance")):
            return holds(node).replace(" is a ", " is not a ")
        case ast.Call():
            return f"“{called_name(node)}” says no"
        case _:
            return f"this does not hold: {holds(node)}"


def _comparison(node: ast.Compare) -> str:
    """Two or three values next to each other."""
    match node:
        case ast.Compare(
            left=ast.Call(func=ast.Name(id="len"), args=[x]), ops=[ast.Gt()], comparators=[most]
        ):
            return f"{value(x)} has more than {value(most)} entries"
        case ast.Compare(left=left, ops=[op], comparators=[right]):
            return _compared(value(left), op, right)
        case ast.Compare(ops=[ast.Eq(), ast.Eq()]):
            return f"all three values are equal ({ast.unparse(node)})"
        case ast.Compare(left=left, ops=[ast.Lt(), ast.Lt()], comparators=[middle, right]):
            return f"{value(middle)} lies between {value(left)} and {value(right)}"
        case ast.Compare(ops=[_, _]):
            return ast.unparse(node)
        case _:
            return UNSAID


def holds(node: ast.AST) -> str:
    """A condition in words."""
    match node:
        case ast.BoolOp(op=op, values=parts):
            said = (" and " if isinstance(op, ast.And) else " or ").join(map(holds, parts))
        case ast.UnaryOp(op=ast.Not(), operand=x):
            said = _not(x)
        case ast.Compare():
            said = _comparison(node)
        case ast.Call(func=ast.Name(id="isinstance"), args=[x, ast.Name(id=kind)]):
            said = f"{value(x)} is a {plain(kind)}"
        case ast.Call():
            said = f"“{called_name(node)}” says yes"
        case ast.Constant(value=x):
            said = "always" if x else "never"
        case _:
            said = f"{value(node)} is set"
    return said


def _assigned(targets: list[ast.expr], given: ast.expr | None) -> str:
    first = targets[0]
    kept = isinstance(first, ast.Attribute | ast.Subscript)
    names = [value(x) for x in (first.elts if isinstance(first, ast.Tuple) else [first])]
    named = " and ".join(name for name in names if name != UNSAID) or "a value"
    if kept:
        return f"Saves {value(given)} as {named}"
    if isinstance(given, ast.Call | ast.Await) and value(given).startswith("the result of "):
        what = value(given).removeprefix("the result of ")
        return f"Calls {what} and keeps the result as {named}"
    return f"Works out {named}: {value(given)}"


def _opened(node: ast.With | ast.AsyncWith) -> str:
    text = ast.unparse(node.items[0].context_expr)
    if LOCK.search(text):
        return "Waits for its turn, so that two changes can't mix"
    what = node.items[0].context_expr
    name = called_name(what) if isinstance(what, ast.Call) else value(what)
    return f"Uses {name}, and closes it again at the end"


def _stopped(node: ast.Raise) -> str:
    match node.exc:
        case None:
            return "Passes the same error on"
        case ast.Call(func=ast.Name(id=x), args=[ast.Constant(value=str() as says), *_]):
            return f"Stops with the error {x}: “{says}”"
        case ast.Name(id=x) | ast.Call(func=ast.Name(id=x)):
            return f"Stops with the error {x}"
        case _:
            return "Stops with an error"


def _kept(node: ast.stmt) -> str:
    """A line that keeps, changes or adds a value, or asks something else to."""
    match node:
        case ast.Expr(
            value=ast.Call(func=ast.Attribute(value=x, attr="append" | "add"), args=[one])
        ):
            said = f"Adds {value(one)} to {value(x)}"
        case ast.Expr(value=ast.Call(func=ast.Attribute(value=x, attr="clear"))):
            said = f"Empties {value(x)}"
        case ast.Assign(targets=targets, value=given):
            said = _assigned(targets, given)
        case ast.AnnAssign(target=target, value=given):
            said = _assigned([target], given)
        case ast.AugAssign(target=target, op=op, value=given):
            said = f"Changes {value(target)}: {SUMS.get(type(op), 'with')} {value(given)}"
        case (
            ast.Expr(value=ast.Call() as call) | ast.Expr(value=ast.Await(value=ast.Call() as call))
        ):
            said = f"Calls {called_name(call)}"
        case _:
            said = ""
    return said


def _way(node: ast.stmt) -> str:
    """A line that decides which lines run next."""
    match node:
        case ast.If(test=test):
            said = f"Checks whether {holds(test)}"
        case ast.For(target=one, iter=all_) | ast.AsyncFor(target=one, iter=all_):
            single = f", one {value(one)} at a time" if isinstance(one, ast.Name) else ""
            said = f"Goes through {_listed(all_)}{single}"
        case ast.While(test=ast.Constant()):
            said = "Repeats until something inside ends it"
        case ast.While(test=test):
            said = f"Repeats while {holds(test)}"
        case ast.Match(subject=x):
            said = f"Chooses by {value(x)}"
        case ast.Return(value=x):
            said = f"Returns {value(x)}"
        case ast.Raise():
            said = _stopped(node)
        case _:
            said = _block(node)
    return said


def _block(node: ast.stmt) -> str:
    """A line that opens a block, or leaves one."""
    match node:
        case ast.With() | ast.AsyncWith():
            said = _opened(node)
        case ast.Try():
            said = "Tries this, and is ready if it fails"
        case ast.Continue():
            said = "Goes on with the next one"
        case ast.Break():
            said = "Leaves the loop"
        case ast.FunctionDef(name=x) | ast.AsyncFunctionDef(name=x) | ast.ClassDef(name=x):
            said = f"Gets a small helper ready: {plain(x)}"
        case _:
            said = ""
    return said


def _listed(node: ast.AST) -> str:
    found = value(node)
    return (
        f"the {found}"
        if isinstance(node, ast.Name | ast.Attribute) and not found.startswith("the ")
        else found
    )


def told(node: ast.stmt) -> str:
    """One sentence for one statement."""
    said = re.sub(r"[{}\[\]()=*_]", " ", _way(node) or _kept(node) or "Does one small step")
    said = re.sub(r"\s+", " ", said).strip()
    if len(said) >= LONGEST:
        said = said[: LONGEST - 14].rsplit(" ", 1)[0] + " and so on"
    return said.rstrip(".") + "."
