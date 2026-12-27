"""Checks the finished data: every part that is named must be there."""


def broken(parts: dict[str, dict], plant: dict, flows: list[dict], blocks: dict) -> list[str]:
    """Every name in the data that leads nowhere, with the place it stands in."""
    machines = {machine["id"] for machine in plant["machines"]}
    out: list[str] = []

    def look(found: object, known: object, where: str) -> None:
        if found is not None and found not in known:
            out.append(f"{where} names {found}, which is not there")

    for key, part in parts.items():
        look(part["parent"], parts, key)
        for name in (
            "inside",
            "uses",
            "usedby",
            "callers",
            "tests",
            "gaps",
            "imports",
            "port",
            "users",
            "readby",
        ):
            for other in part.get(name, []):
                look(other, parts, f"{key}, under {name}")
        for other, _ in part.get("calls", []):
            look(other, parts, f"{key}, under calls")
    for machine in plant["machines"]:
        for other in machine["inside"]:
            look(other, parts, machine["name"])
        for gap in machine["gaps"]:
            look(f"g:{gap}", parts, machine["name"])
    for call in plant["calls"]:
        look(call["from"], machines, call["fn"])
        look(call["to"], machines, call["fn"])
    for way in flows:
        for edge in way["edges"]:
            look(edge[0], machines, way["name"])
            look(edge[1], machines, way["name"])
            look(edge[3], parts, way["name"])
    for key, body in blocks.items():
        for other in _named(body):
            look(other, parts, key)
    return out


def _named(blocks: list[dict]) -> list[str]:
    out: list[str] = []
    for block in blocks:
        out += block.get("go", [])
        for name in ("in", "else", "end"):
            out += _named(block.get(name, []))
        for caught in block.get("on", []):
            out += _named(caught["in"])
    return out
