"""Repository display roles, independent of test discovery and execution."""

import re
import tomllib
from pathlib import Path, PurePosixPath

from tellback.data import Data
from tellback.reader import CODE

ROLES = (
    "runtime",
    "helper",
    "contract",
    "interface",
    "fixture",
    "migration",
    "tests",
    "docs",
    "tools",
    "generated",
    "config",
    "archive",
    "other",
)


def rules(root: Path) -> list[Data]:
    """Load ordered project overrides with an actionable error on invalid metadata."""
    path = root / ".tellback/files.toml"
    if not path.is_file():
        return []
    table = tomllib.loads(path.read_text(encoding="utf-8"))
    entries = table.get("rule", [])
    if set(table) - {"rule"} or not isinstance(entries, list):
        raise ValueError("Use [[rule]] in .tellback/files.toml")
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or entry.get("role") not in ROLES
            or not isinstance(entry.get("paths"), list)
            or not entry["paths"]
            or not all(isinstance(p, str) and p for p in entry["paths"])
        ):
            raise ValueError("Each [[rule]] needs paths and a valid role in .tellback/files.toml")
        for field in ("consumers", "provides"):
            values = entry.get(field, [])
            if not isinstance(values, list) or not all(isinstance(v, str) and v for v in values):
                raise ValueError(f"{field} must list component IDs in .tellback/files.toml")
        if "provider" in entry and not isinstance(entry["provider"], str):
            raise ValueError("provider must be a component ID")
    return entries


def classify(name: str, overrides: list[Data], *, test: bool) -> tuple[str, str]:
    """First matching project rule wins. Directory patterns include descendants."""
    path = PurePosixPath(name)
    for rule in overrides:
        for pattern in rule["paths"]:
            if path.full_match(pattern):
                return rule["role"], pattern
    folders = set(path.parts[:-1])
    return convention(path, folders, test=test)


def convention(path: PurePosixPath, folders: set[str], *, test: bool) -> tuple[str, str]:
    """Use a naming convention when the project provides no override."""
    if "fixtures" in folders or path.name == "conftest.py":
        return "fixture", "Test support"
    if test or folders & {"tests", "test", "__tests__"}:
        return "tests", "Test convention"
    if folders & {"generated", "vendor", "dist"}:
        return "generated", "Generated or vendor folder"
    if folders & {"archive", "archived", "legacy"}:
        return "archive", "Archive folder"
    if folders & {"docs", "doc"} or path.suffix in {".md", ".rst", ".adoc"}:
        return "docs", "Document convention"
    return support_role(path, folders)


def support_role(path: PurePosixPath, folders: set[str]) -> tuple[str, str]:
    """Classify infrastructure paths."""
    if folders & {"scripts", "tools", ".github", "examples"}:
        return "tools", "Support folder"
    return source_role(path, folders)


def source_role(path: PurePosixPath, folders: set[str]) -> tuple[str, str]:
    """Distinguish source roles and storage formats."""
    if path.name.endswith(".schema.json"):
        return "contract", "Schema file"
    if path.suffix in {".toml", ".yml", ".yaml", ".ini", ".json"}:
        return "config", "Configuration extension"
    if folders & {"contracts", "schemas", "proto"}:
        return "contract", "Schema or contract"
    if path.suffix in {".proto", ".graphql", ".avsc"}:
        return "contract", "Protocol format"
    if folders & {"ports", "interfaces"} or path.suffix in {".pyi", ".idl"}:
        return "interface", "Interface definition"
    return implementation(path, folders)


def implementation(path: PurePosixPath, folders: set[str]) -> tuple[str, str]:
    """Classify remaining executable inputs."""
    if folders & {"helpers", "utils"} or path.stem in {"helpers", "utils"}:
        return "helper", "Shared helper"
    if "migrations" in folders:
        return "migration", "Storage migration"
    if path.suffix in CODE:
        return "runtime", "Source extension"
    return "other", "Unclassified"


def boundary(root: Path, name: str, component: str, overrides: list[Data]) -> Data:
    """Read declared dependencies and public names without assuming a call occurred."""
    path = root / name
    result: Data = {"provider": component, "consumers": [], "provides": [], "source": ""}
    if path.name == "SPEC.md" and path.is_file():
        for line in path.read_text(encoding="utf8").splitlines():
            if line.startswith("- **Used by:**"):
                result["consumers"] = re.findall(r"\[([^\]]+)\]\(", line)
                result["source"] = name
            if line.startswith("- **What others see:**"):
                result["provides"] = [line.split("**")[-1].strip()]
                result["source"] = name
    for rule in overrides:
        if any(PurePosixPath(name).full_match(p) for p in rule["paths"]):
            for key in ("provider", "consumers", "provides"):
                if key in rule:
                    result[key] = rule[key]
                    result["source"] = ".tellback/files.toml"
            break
    return result


def relationships(root: Path, inventory: list[list[str]], overrides: list[Data]) -> Data:
    """Include declared connections and unresolved contract owners."""
    links = {}
    for name, component, role, _ in inventory:
        link = boundary(root, name, component, overrides)
        if link["source"] or role in {"interface", "contract"}:
            links[name] = link
    return links
