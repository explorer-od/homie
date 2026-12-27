"""The one ordered list of names, and the numbers that follow from it."""

NUMBERED = {"class", "function"}


def numbers(names: dict, parts: dict[str, dict], own: dict[str, str]) -> dict[str, str]:
    """A number for every department, machine and part of a machine: "3", "3.2", "3.2.4".

    Parts count as they stand in the code: file by file, in the order a machine names its files, and line by line.
    """
    out: dict[str, str] = {}
    order = {file: place for place, file in enumerate(own)}
    for number, dept in enumerate(names["departments"], 1):
        out[f"D:{dept['id']}"] = str(number)
        machines = [m for m in names["machines"] if m["dept"] == dept["id"]]
        for second, machine in enumerate(machines, 1):
            out[f"x:{machine['id']}"] = f"{number}.{second}"
            inner = [
                (order[part["file"]], part["line"], key)
                for key, part in parts.items()
                if part["kind"] in NUMBERED and own.get(part.get("file", "")) == machine["id"]
            ]
            for third, (_, _, key) in enumerate(sorted(inner), 1):
                out[key] = f"{number}.{second}.{third}"
    return out


def left_over(names: dict, texts: dict[str, str]) -> list[str]:
    """Every place that still uses a name that is gone, or speaks of a machine as of a person."""
    return [
        f"{file}: “{word}”"
        for file, text in texts.items()
        for word in [*names["gone"], *names["persons"]]
        if word.lower() in text.lower()
    ]


def joined(names: dict, given: list[dict], kind: str) -> list[dict]:
    """The hand-written sentences in the order of the list, each with its name and meaning."""
    said = {one["id"]: one for one in given}
    wanted = [one["id"] for one in names[kind]]
    if sorted(said) != sorted(wanted):
        lost = sorted(set(said) ^ set(wanted))
        raise ValueError(f"words/names.json and words/machines.json differ: {', '.join(lost)}")
    return [{**said[one["id"]], **one} for one in names[kind]]
