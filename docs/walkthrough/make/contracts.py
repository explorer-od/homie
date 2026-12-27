"""The messages homie understands, read from their schema files, with who writes and reads each field."""

import json

from docs.walkthrough.make.repo import Repo, words

LIMITS = "minLength maxLength minItems maxItems minimum maximum pattern enum const".split()
SCHEMAS = "contracts/schemas/"


def _fields(node: dict, use: dict, before: str = "") -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for name, value in node["properties"].items():
        path = before + name
        written, read = use.get(path, ["not written down here yet"] * 2)
        out.append(
            {
                "path": path,
                "type": value["type"],
                "required": name in node.get("required", []),
                "meaning": value.get("description", ""),
                "limits": {x: value[x] for x in LIMITS if x in value},
                "written_by": written,
                "read_by": read,
            }
        )
        if value["type"] == "array" and value["items"].get("type") == "object":
            out += _fields(value["items"], use, f"{path}[].")
    return out


def contracts(repo: Repo) -> list[dict[str, object]]:
    """Every format, its fields and their limits."""
    use, out = words("fields")["fields"], []
    for path in sorted(
        f for f in repo.files if f.startswith(SCHEMAS) and f.endswith(".schema.json")
    ):
        schema = json.loads(repo.read(path))
        key = path.removeprefix(SCHEMAS).removesuffix(".schema.json")
        out.append(
            {
                "format": schema["$id"],
                "title": schema["title"],
                "meaning": schema["description"],
                "schema": path,
                "type": f"contracts/generated/{key.replace('.', '_')}.py",
                "fields": _fields(schema, use.get(key, {})),
            }
        )
    return out
