"""Toolkits: one file with colours, corners, drawings, marks and page settings for any project.

A project names one in .tellback/kit.toml. Its own look.toml, page.toml, icons.toml and marks.toml
win over the toolkit, line by line. None of them can change what is said, only how it is drawn.
"""

import re
import tomllib
from fnmatch import fnmatch
from pathlib import Path

from tellback.data import Data, is_list, is_table
from tellback.look import css, look
from tellback.own import read

HERE = Path(__file__).parent
END = ".kit.toml"
KITS = {f.name.removesuffix(END): f for f in sorted(HERE.glob(f"*{END}"))}
HOLDS: Data = {"says": "", "look": {}, "page": {}, "icons": {}, "mark": []}
LINES = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9 .,|-]+")
TONES = range(1, 7)


def files(root: Path) -> dict[str, Path]:
    """The toolkits that come with Tellback, and the project's own. Its own wins."""
    own = sorted((root / ".tellback").glob(f"*{END}"))
    return {**KITS, **{f.name.removesuffix(END): f for f in own}}


def opened(name: str, file: Path) -> tuple[Data, list[str]]:
    """One toolkit without the lines that are wrong, and which those are."""
    held, bad = read(file)
    kit: Data = {"name": name}
    for key, value in held.items():
        if key not in HOLDS:
            bad.append(f"{file.name}: there is no setting {key}. Choose from: {', '.join(HOLDS)}")
        elif is_table(HOLDS[key]) and not is_table(value):
            bad.append(f"{file.name}: {key} must be a table")
        else:
            kit[key] = value
    return kit, bad


def using(root: Path) -> tuple[Data, list[str]]:
    """The toolkit that a project chose, and what is wrong in it. Without a choice it is empty."""
    file, none = root / ".tellback/kit.toml", {"name": ""}
    said, bad = read(file)
    if "use" not in said:
        return none, bad
    name, known = said["use"], files(root)
    if not isinstance(name, str):
        return none, [f"{file.name}: use must be the name of a toolkit"]
    if name not in known:
        return none, [f"{file.name}: there is no toolkit {name}. Choose from: {', '.join(known)}"]
    return opened(name, known[name])


def kits(root: Path) -> list[Data]:
    """Every toolkit that the project can choose, with its look, so that a page can try it on."""
    used = using(root)[0]["name"]
    out: list[Data] = []
    for name, file in files(root).items():
        kit, _ = opened(name, file)
        whole, _ = look(root / ".tellback" / f"{name}.none", kit)
        out.append(
            {"name": name, "says": kit.get("says", ""), "css": css(whole), "used": name == used}
        )
    return out


def drawings(root: Path, kit: Data) -> tuple[dict[str, str], list[str]]:
    """Every drawing: Tellback's, then the toolkit's, then the project's own."""
    out: dict[str, str] = tomllib.loads((HERE / "icons.toml").read_text(encoding="utf-8"))
    own, bad = read(root / ".tellback/icons.toml")
    for file, before, given in (
        (f"{kit['name']}{END}", "icons.", kit.get("icons", {})),
        ("icons.toml", "", own),
    ):
        for name, value in given.items():
            if isinstance(value, str) and LINES.fullmatch(value):
                out[name] = value
            else:
                bad.append(f"{file}: {before}{name} must be lines, like M5 5h14v14H5z")
    return out, bad


def _amiss(rule: object, names: list[str], drawn: set[str], *, own: bool) -> str:
    """What is wrong with one rule, or nothing. Only a project's own rule must fit something."""
    if not is_table(rule) or not is_list(rule.get("paths")) or not rule["paths"]:
        return "each mark needs paths, a list of areas or folders"
    if (icon := rule.get("icon")) is not None and icon not in drawn:
        return f"there is no drawing {icon}"
    if (tone := rule.get("tone")) is not None and tone not in TONES:
        return f"tone {tone} isn't one of {', '.join(map(str, TONES))}"
    lost = [p for p in rule["paths"] if not any(fnmatch(n, str(p)) for n in names)]
    return f"{lost[0]} fits no area and no part" if own and lost else ""


def marks(
    rules: list[tuple[str, object]], names: list[str], drawn: set[str]
) -> tuple[Data, list[str]]:
    """The drawing and the tone of each area and part, and what is wrong. The first fit wins."""
    good: list[Data] = []
    bad: list[str] = []
    for file, given in rules:
        if not is_list(given):
            bad.append(f"{file}: mark must be a list, each one under [[mark]]")
            continue
        for rule in given:
            if why := _amiss(rule, names, drawn, own=not file.endswith(END)):
                bad.append(f"{file}: {why}")
            else:
                good.append(rule)
    out: Data = {}
    for name in names:
        for rule in good:
            if any(fnmatch(name, str(p)) for p in rule["paths"]):
                out[name] = {k: rule[k] for k in ("icon", "tone") if k in rule}
                break
    return out, bad


def dressed(root: Path, names: list[str]) -> tuple[Data, list[str]]:
    """What a page needs to draw a project its own way, and what is wrong in its files."""
    kit, bad = using(root)
    drawn, lost = drawings(root, kit)
    own, broken = read(root / ".tellback/marks.toml")
    rules = [("marks.toml", own.get("mark", [])), (f"{kit['name']}{END}", kit.get("mark", []))]
    given, amiss = marks(rules, names, set(drawn))
    return {"kits": kits(root), "marks": given}, [*bad, *lost, *broken, *amiss]
