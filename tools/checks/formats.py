"""Schema files are the source of every message format. Python is made from them."""

import json
import keyword
import subprocess
import sys
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel

from tools.checks import repo
from tools.checks.result import Context, Finding, Result
from tools.checks.runner import ToolMissingError

Schema = dict[str, Any]
SOURCE, MADE = "contracts/schemas/", "contracts/generated/"
SUFFIX = ".schema.json"
MAX_TEXT = 70  # longer text would not fit on a line of the made file
SCALARS = {"string": "str", "integer": "int", "number": "float", "boolean": "bool"}
# Schema word -> the same limit on a checked field.
LIMITS = {
    "maxLength": "max_length",
    "minLength": "min_length",
    "maxItems": "max_length",
    "minItems": "min_length",
    "maximum": "le",
    "minimum": "ge",
    "pattern": "pattern",
}
COMMON = {"type", "description", "default"}
ALLOWED = {
    "object": COMMON | {"$schema", "$id", "title", "properties", "required"},
    "array": COMMON | {"items", "maxItems", "minItems"},
    "string": COMMON | {"maxLength", "minLength", "pattern", "enum", "const"},
    "integer": COMMON | {"minimum", "maximum", "enum", "const"},
    "number": COMMON | {"minimum", "maximum"},
    "boolean": COMMON | {"const"},
}
NEEDED = {
    "integer": {"minimum", "maximum"},
    "number": {"minimum", "maximum"},
    "string": {"maxLength"},
    "array": {"maxItems", "items"},
    "object": {"properties"},
}
# Names the made file already uses.
TAKEN = {"BaseModel", "ConfigDict", "Field", "Literal"}
# Words that say nothing about which messages are accepted.
WORDS = {"description", "title", "$schema", "$id"}


class SchemaError(ValueError):
    """A format file says something we can't turn into a checked type."""


def _check_node(node: Schema, where: str) -> str:
    kind = node.get("type")
    if not isinstance(kind, str) or kind not in ALLOWED:
        raise SchemaError(f"{where}: unknown type {kind!r}")
    unknown = set(node) - ALLOWED[kind]
    if unknown:
        raise SchemaError(f"{where}: {sorted(unknown)} is not supported")
    text = node.get("description")
    if not isinstance(text, str) or not 0 < len(text) <= MAX_TEXT:
        raise SchemaError(f"{where}: needs a description of 1 to {MAX_TEXT} characters")
    fixed = "enum" in node or "const" in node
    needed: set[str] = set() if fixed else NEEDED.get(kind, set[str]())
    missing = {word for word in needed if node.get(word) in (None, {})}
    if missing:
        raise SchemaError(f"{where}: needs {sorted(missing)}")
    return kind


def _name(name: str, where: str) -> str:
    reserved = (
        keyword.iskeyword(name) or name.startswith(("_", "model_")) or hasattr(BaseModel, name)
    )
    if not name.isidentifier() or reserved:
        raise SchemaError(f"{where}: {name!r} can't be used as a name")
    return name


def _type(node: Schema, label: str, classes: list[str]) -> str:
    kind = _check_node(node, label)
    if "const" in node:
        return f"Literal[{node['const']!r}]"
    if "enum" in node:
        return f"Literal[{', '.join(map(repr, node['enum']))}]"
    if kind == "object":
        return _class(node, label, classes)
    if kind == "array":
        return f"list[{_type(node['items'], f'{label}Item', classes)}]"
    return SCALARS[kind]


def _field(name: str, node: Schema, required: bool, type_name: str) -> str:
    if required == ("default" in node):
        raise SchemaError(f"{name}: an optional field needs a default, a required one none")
    options = [] if required else [f"default={node['default']!r}"]
    options.append(f"description={node['description']!r}")
    if not {"enum", "const"} & set(node):
        options += [f"{LIMITS[word]}={node[word]!r}" for word in LIMITS if word in node]
    return f"    {name}: {type_name} = Field({', '.join(options)})"


def _class(node: Schema, label: str, classes: list[str]) -> str:
    if label in TAKEN or any(c.startswith(f"class {label}(") for c in classes):
        raise SchemaError(f"{label}: two types would get this name")
    required = set(node.get("required", []))
    fields: list[str] = []
    for name, child in node["properties"].items():
        type_name = _type(child, label + _name(name, label).title().replace("_", ""), classes)
        fields.append(_field(name, child, name in required, type_name))
    head = f"class {label}(BaseModel):\n    {node['description']!r}\n\n"
    options = 'extra="allow", strict=True, frozen=True, validate_default=True'
    config = f"    model_config = ConfigDict({options})\n\n"
    classes.append(head + config + "\n".join(fields))
    return label


def _format(root: Path, source: str) -> str:
    target = str(root / MADE / "made.py")
    command = [sys.executable, "-m", "ruff", "format", "--stdin-filename", target, "-"]
    done = subprocess.run(command, input=source, capture_output=True, text=True, check=False)
    if done.returncode:
        raise ToolMissingError(f"ruff format: {done.stderr.strip()[:200]}")
    return done.stdout


def make(root: Path, schema: Schema) -> str:
    """The Python for one format file."""
    classes: list[str] = []
    if _check_node(schema, "format") != "object":
        raise SchemaError("format: the whole message must be an object")
    _class(schema, _name(str(schema.get("title", "")), "title"), classes)
    body = "\n\n\n".join(classes)
    typing = "from typing import Literal\n\n" if "Literal[" in body else ""
    head = '"""Made from a format file by tools/checks/formats.py. Do not edit."""\n\n'
    imports = f"{typing}from pydantic import BaseModel, ConfigDict, Field\n\n\n"
    return _format(root, head + imports + body + "\n")


def _read(text: str) -> Schema:
    try:
        content = json.loads(text)
    except json.JSONDecodeError as error:
        raise SchemaError(f"not readable JSON: {error}") from error
    if not isinstance(content, dict):
        raise SchemaError("a format file holds one object")
    return cast("Schema", content)


def _sources(root: Path) -> list[str]:
    return [p for p in repo.files(root) if p.startswith(SOURCE) and p.endswith(SUFFIX)]


def _target(path: str) -> str:
    return MADE + Path(path).name.removesuffix(SUFFIX).replace(".", "_") + ".py"


def write_all(root: Path) -> None:
    for path in _sources(root):
        target = root / _target(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(make(root, _read((root / path).read_text())))


def _shape(node: Any) -> Any:
    """A format with its explanations removed, so only what it accepts is compared."""
    if not isinstance(node, dict):
        return node
    items = cast("Schema", node).items()
    return {
        k: {n: _shape(v) for n, v in value.items()} if k == "properties" else _shape(value)
        for k, value in items
        if k not in WORDS
    }


def _breaks(old: Schema, new: Schema) -> bool:
    """True unless `new` is `old` with, at most, optional fields added."""
    if "properties" not in old:
        inner = "items" in old and "items" in new
        if inner and _breaks(old["items"], new["items"]):
            return True
        return {k: v for k, v in old.items() if k != "items"} != {
            k: v for k, v in new.items() if k != "items"
        }
    before, now = old["properties"], new.get("properties", {})
    if any(name not in now or _breaks(before[name], now[name]) for name in before):
        return True
    rest = [{k: v for k, v in s.items() if k != "properties"} for s in (old, new)]
    return rest[0] != rest[1]


def _compatible(context: Context) -> list[Finding]:
    if not context.base:
        return []
    root, base = context.root, context.base
    names = repo.git(root, "ls-tree", "-r", "--name-only", base, "--", SOURCE).split()
    found: list[Finding] = []
    for path in (p for p in names if p.endswith(SUFFIX)):
        old = _shape(_read(repo.git(root, "show", f"{base}:{path}")))
        gone = not (root / path).is_file()
        new: Schema = {} if gone else _shape(_read((root / path).read_text()))
        if _breaks(old, new):
            fix = "only add optional fields, or add a new major version beside this one"
            found.append(Finding("CON-1", path, "old messages would stop working", fix))
    return found


def _matches(root: Path) -> list[Finding]:
    found: list[Finding] = []
    wanted = {_target(path): path for path in _sources(root)}
    for target, path in wanted.items():
        try:
            made = make(root, _read((root / path).read_text()))
        except SchemaError as error:
            found.append(Finding("SCH-1", path, str(error), "repair the format file"))
            continue
        if not (root / target).is_file() or (root / target).read_text() != made:
            fix = "run `uv run python -m tools.checks.formats`"
            found.append(Finding("GEN-1", target, "is not what the format file makes", fix))
    for path in repo.files(root):
        made_here = path.startswith(MADE) and path.endswith(".py") and not repo.is_test(path)
        if made_here and path not in wanted and not path.endswith("__init__.py"):
            found.append(Finding("GEN-1", path, "has no format file", "delete it"))
    return found


def check(context: Context) -> Result:
    paths = _sources(context.root)
    findings = _matches(context.root)
    # Comparing with the base only makes sense once every file can be read.
    findings = findings or _compatible(context)
    if not paths and not findings:
        return Result("formats", not_applicable="no schemas yet")
    return Result("formats", tuple(findings), f"{len(paths)} format files")


if __name__ == "__main__":
    write_all(Path.cwd())
