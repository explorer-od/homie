"""Join declared requirements to test runner observations by stable IDs and tags."""

import re
import tomllib
from fnmatch import fnmatchcase
from pathlib import Path

from tellback.data import Data


def matrix(root: Path, stations: Data, cases: list[Data]) -> list[Data]:
    """Keep every requirement, including requirements with no matching execution."""
    path = root / ".tellback/specs.toml"
    meta = tomllib.loads(path.read_text(encoding="utf8")) if path.is_file() else {}
    rows: dict[tuple[str, str], Data] = {}
    for component, station in stations.items():
        for rule in station["rules"]:
            rows[component, rule["id"]] = {
                "component": component,
                "key": rule["id"],
                "text": rule["says"],
                "kind": "Rule",
                "source": rule["file"],
                "matches": [],
            }
    declared: list[Data] = meta.get("requirement", [])
    for entry in declared:
        key: tuple[str, str] = (entry["component"], entry["id"])
        if key[0] not in stations or key in rows:
            raise ValueError(f"Unknown component or duplicate requirement {key}")
        rows[key] = {
            "component": key[0],
            "key": key[1],
            "text": entry["text"],
            "kind": entry.get("kind", "Requirement"),
            "source": ".tellback/specs.toml",
            "matches": [],
        }
    groups: list[Data] = meta.get("group", [])
    validate_groups(rows, groups)
    for index, case in enumerate(cases):
        for key, labels in links(rows, groups, case).items():
            rows[key]["matches"].append([index, labels])
    return list(rows.values())


def validate_groups(rows: dict[tuple[str, str], Data], groups: list[Data]) -> None:
    """Report missing selectors and invalid IDs before drawing the matrix."""
    for group in groups:
        if not group.get("cases") and not group.get("tags"):
            raise ValueError("Each group needs test IDs or runner tags")
        for key in group["requirements"]:
            if (group["component"], key) not in rows:
                raise ValueError(f"Unknown requirement {key}")


def links(
    rows: dict[tuple[str, str], Data], groups: list[Data], case: Data
) -> dict[tuple[str, str], list[str]]:
    """Match each case once per requirement even when several tags apply."""
    name = case["id"]
    marker = re.match(r"test_([a-z]+)(\d+)_", name.split("::")[-1], re.IGNORECASE)
    identifier = f"{marker[1]}-{marker[2]}".upper() if marker else ""
    linked: dict[tuple[str, str], list[str]] = {}
    for group in groups:
        if any(fnmatchcase(name, p) for p in group.get("cases", [])) or set(
            group.get("tags", [])
        ).intersection(case.get("tags", [])):
            for key in group["requirements"]:
                linked.setdefault((group["component"], key), []).append(group["name"])
    for key in rows:
        if key[1] == identifier:
            linked.setdefault(key, ["Test ID"])
    return linked
