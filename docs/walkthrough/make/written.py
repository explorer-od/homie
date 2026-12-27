"""Gives every function a sentence: the hand-written one, or else one made from its first and last statement."""

from docs.walkthrough.make.code_map import Part


def explained(parts: dict[str, Part], flow: dict[str, list], written: dict[str, dict]) -> list[str]:
    """Add the sentences to the map. Returns the written ones that no longer have a function."""
    for key, part in parts.items():
        if part["kind"] != "function":
            continue
        if own := written.get(key.removeprefix("d:")):
            part.update({"says": own["does"], "why": own["why"]})
        elif not part.get("says") and (said := [block["s"] for block in flow.get(key, [])]):
            last = f" At the end: {said[-1][0].lower()}{said[-1][1:]}" if len(said) > 1 else ""
            part["says"] = said[0] + last
    return [name for name in written if f"d:{name}" not in parts]
