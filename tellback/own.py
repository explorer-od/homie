"""Mixes a project's own settings into the usual ones. A wrong line is named and changes nothing."""

import tomllib
from collections.abc import Callable
from pathlib import Path

from tellback.data import Data, is_table


def read(file: Path) -> tuple[Data, list[str]]:
    """What a file of settings holds, and why it can't be read. No file is no setting."""
    if not file.is_file():
        return {}, []
    try:
        return tomllib.loads(file.read_text(encoding="utf-8")), []
    except tomllib.TOMLDecodeError as error:
        return {}, [f"{file.name} can't be read: {error}"]


def layers(file: Path, kit: Data, part: str) -> tuple[list[tuple[str, Data]], list[str]]:
    """What the chosen toolkit says about this, then what the project itself says."""
    own, bad = read(file)
    given = kit.get(part, {})
    return [(f"{kit.get('name', '')}.kit.toml", given), (file.name, own)], bad


def settings(
    usual: Path, file: Path, wrong: Callable[[str, object, object], str], kit: Data
) -> tuple[Data, list[str]]:
    """The usual settings with the toolkit's and the project's own on top, and what is wrong."""
    whole: Data = tomllib.loads(usual.read_text(encoding="utf-8"))
    given, bad = layers(file, kit, usual.stem)

    def mix(name: str, into: Data, own: Data, before: str) -> None:
        for one, value in own.items():
            key = before + one
            if one not in into:
                bad.append(f"{name}: there is no setting {key}")
            elif is_table(into[one]):
                if is_table(value):
                    mix(name, into[one], value, f"{key}.")
                else:
                    bad.append(f"{name}: {key} must be a table")
            elif why := wrong(key, into[one], value):
                bad.append(f"{name}: {key} {why}")
            else:
                into[one] = value

    for name, own in given:
        mix(name, whole, own, "")
    return whole, bad
