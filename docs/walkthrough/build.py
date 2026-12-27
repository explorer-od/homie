"""Builds the walkthrough from the repository it sits in."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from docs.walkthrough.asked import HOMES, PLACES
from docs.walkthrough.evidence import evidence
from docs.walkthrough.make.atlas import Atlas
from docs.walkthrough.make.claims import STATES, Claims, counted
from docs.walkthrough.make.contracts import contracts
from docs.walkthrough.make.flow import flow
from docs.walkthrough.make.flows import Flows
from docs.walkthrough.make.libraries import libraries
from docs.walkthrough.make.links import broken
from docs.walkthrough.make.machines import Machines
from docs.walkthrough.make.repo import HERE, Repo, save, words
from docs.walkthrough.make.routes import followed, routes
from docs.walkthrough.make.scenes import scenes
from docs.walkthrough.make.written import explained

ROOT = HERE.parents[1]
OUT, KEPT = HERE / "build", HERE / "build.kept"


class BuildError(Exception):
    """The page could not be made. The message says what to repair."""


def gaps(repo: Repo) -> dict[str, object]:
    """The hand-written gaps, each with the line of code or paper it points to."""
    given = words("gaps")
    placed = [
        {
            **gap,
            "at": [repo.place(at["file"], at["find"], f"gap “{gap['name']}”") for at in gap["at"]],
        }
        for gap in given["gaps"]
    ]
    return {"states": given["states"], "gaps": placed}


def record() -> dict[str, object]:
    """Run homie's own code with its stand-ins, in a process of its own, and read what was seen."""
    with tempfile.TemporaryDirectory() as folder:
        command = [sys.executable, "-m", "docs.walkthrough.record", folder]
        done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
        if done.returncode:
            raise BuildError(
                "homie's code could not be recorded. Its inner parts may have changed: repair "
                f"docs/walkthrough/record.\n{done.stderr.strip()[-1500:]}"
            )
        return {
            p.stem: json.loads(p.read_text(encoding="utf-8")) for p in Path(folder).glob("*.json")
        }


def page_data(repo: Repo, seen: dict[str, object], out: Path) -> list[str]:
    """Write every data file, and return the names that lead nowhere."""
    missing, formats = gaps(repo), contracts(repo)
    atlas = Atlas(repo, missing["gaps"], formats)
    parts = atlas.make()
    blocks = flow(repo, parts)
    gone = explained(parts, blocks["flow"], words("functions")["functions"])
    repo.stale += [f"words/functions.json tells about {name}, which is gone" for name in gone]
    results = evidence(repo)
    claims = Claims(repo, parts, results).make()
    machines = Machines(repo, parts, [*seen["runs"], *seen["routes"]])
    plant = machines.make()
    flows = Flows(machines, seen["runs"], seen["routes"])
    ways, loops = flows.ways(), flows.jobs()
    source = {f: repo.read(f) for f in atlas.code if f not in atlas.tests}
    made = {
        "about": {**repo.state(), "content": repo.content(), "homes": HOMES, "places": PLACES},
        "atlas": parts,
        "flow": blocks,
        "plant": plant,
        "claims": {
            "states": STATES,
            "count": counted(claims),
            "claims": claims,
            "results": results,
        },
        "names": words("names"),
        "why": words("steps")["why"],
        "scenes": scenes(seen["home"], seen["runs"]),
        "touchpoints": words("touchpoints"),
        "guide": words("guide")["stops"],
        "wires": words("wires")["wires"],
        "gaps": missing,
        "contracts": formats,
        "flows": ways,
        "loops": loops,
        "routes": [
            *routes(seen["routes"]),
            *(followed(run, run["title"]) for run in seen["home"]["traces"].values()),
        ],
        "ends": words("flows")["ends"],
        "jobs": [run for run in seen["runs"] if run["id"] in {job["id"] for job in loops}],
        "sources": atlas.papers | source,
        "tests": atlas.tests,
    }
    for name, data in made.items():
        save(out / "data", name, data)
    return broken(parts, plant, ways, blocks["flow"])


def build(out: Path = OUT) -> Path:
    """Make the whole page in one folder, and say what no longer fits homie's code."""
    repo = Repo(ROOT)
    fresh = out.with_name(out.name + ".new")
    shutil.rmtree(fresh, ignore_errors=True)
    shutil.copytree(HERE / "page", fresh)
    for name in libraries(KEPT, fresh):
        sys.stdout.write(f"fetched {name}, once\n")
    if lost := page_data(repo, record(), fresh):
        raise BuildError("these names lead nowhere:\n" + "\n".join(lost[:20]))
    shutil.rmtree(out, ignore_errors=True)
    fresh.rename(out)
    for note in repo.stale:
        sys.stdout.write(f"CHECK THIS SENTENCE  {note}\n")
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    state = repo.state()
    files = len(state["changed"])
    changed = f", with {files} changed file{'s' * (files != 1)}" if files else ""
    sys.stdout.write(
        f"built {size / 1e6:.1f} MB from {state['branch']} at {state['commit'][:7]}{changed}\n"
    )
    return out
