"""Mixes a project's own settings into the usual ones. A wrong line is named and changes nothing."""

import tomllib
from collections.abc import Callable
from pathlib import Path

from tellback.data import Data, is_table


def settings(
    usual: Path, file: Path, wrong: Callable[[str, object, object], str]
) -> tuple[Data, list[str]]:
    """The usual settings with the project's own in their place, and what is wrong in its file."""
    whole: Data = tomllib.loads(usual.read_text(encoding="utf-8"))
    if not file.is_file():
        return whole, []
    try:
        own = tomllib.loads(file.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        return whole, [f"{file.name} can't be read: {error}"]
    bad: list[str] = []

    def mix(into: Data, given: Data, before: str) -> None:
        for name, value in given.items():
            key = before + name
            if name not in into:
                bad.append(f"{file.name}: there is no setting {key}")
            elif is_table(into[name]):
                if is_table(value):
                    mix(into[name], value, f"{key}.")
                else:
                    bad.append(f"{file.name}: {key} must be a table")
            elif why := wrong(key, into[name], value):
                bad.append(f"{file.name}: {key} {why}")
            else:
                into[name] = value

    mix(whole, own, "")
    return whole, bad
