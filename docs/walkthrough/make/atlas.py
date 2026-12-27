"""Every part of homie as one connected map.

A part has an id that says what it is: `f:` folder, `m:` module, `c:` class, `d:` function, `p:` other file,
`r:` rule, `k:` contract, `i:` skill, `a:` ability, `s:` setting, `t:` stored table and `g:` gap.
What the stored tables are for is written by hand. The rest is read from the repository.
"""

import json
import re
from pathlib import PurePosixPath as P

from docs.walkthrough.make.calls import Calls
from docs.walkthrough.make.code_map import CodeMap, Part, department
from docs.walkthrough.make.repo import Repo

TABLES = {
    "entries": "Every thing on every list of this home, with the receipt of the request that added it.",
    "undone_receipts": "Receipts of entries that were undone, so that a late copy of the message adds nothing.",
    "kv": "Everything else, as name and value: patches and their keys, skills, undo notes, jobs.",
    "events": "The home's own log: what kind of change, never whose words.",
}
SCHEMA = "harness/adapters/sqlcipher/schema.py"
SETTING_PAPERS = ("harness/app/SPEC.md", "README.md", "compose.yaml", "docs/TECH-STACK.md")


class Atlas(CodeMap):
    """The whole map: the code, and what the papers, skills, settings and gaps add to it."""

    def __init__(self, repo: Repo, gaps: list[Part], contracts: list[Part]) -> None:
        """Take what is not read here: the gaps and the contracts."""
        super().__init__(repo)
        self.gaps, self.contracts = gaps, contracts

    def make(self) -> dict[str, Part]:
        """Read everything, in an order where each part finds what it needs."""
        says = (
            "The whole repository: papers, the harness, the patches, the phone app and the checks."
        )
        self.add("root", "home", "homie", None, says=says)
        self.read_folders()
        for path in self.code:
            self.read_module(path)
        self.read_papers()
        Calls(self.repo, self.parts, self.symbols, self.trees).join()
        self._rules()
        self._contracts()
        self._skills()
        self._settings()
        self._tables()
        self._gaps()
        self._ports()
        return self.parts

    # ---- rules, contracts, skills, settings, tables, gaps

    def _rules(self) -> None:
        if "CONSTITUTION.md" in self.papers:
            text = self.papers["CONSTITUTION.md"]
            for found in re.finditer(r"^(\d+)\. (.*?)(?=^\d+\. |^## |\Z)", text, re.S | re.M):
                says = re.sub(r"\s+", " ", found[2]).strip().replace("**", "")
                where = "p:CONSTITUTION.md"
                key, name = f"r:rule-{found[1]}", f"Rule {found[1]}"
                self.add(key, "rule", name, where, says=says, file=where[2:], dept="documents")
        tests = [x for x in self.parts.values() if x["kind"] == "test"]
        for folder, path in self.specs.items():
            text = self.papers[path]
            for found in re.finditer(r"^\| ([A-Z]{2,4}-\d+) \| (.*?) \| (.*?) \|$", text, re.M):
                key = f"r:{found[1]}"
                if key in self.parts:
                    continue
                named = re.compile(rf"(^|_){found[1].lower().replace('-', '')}(_|$)")
                self.add(
                    key,
                    "rule",
                    found[1],
                    f"f:{folder}" if folder else "root",
                    says=found[2],
                    breaks=found[3],
                    file=path,
                    line=text[: found.start()].count("\n") + 1,
                    tests=[x["id"] for x in tests if named.search(str(x["name"]))],
                    dept=department(folder),
                )
        for part in [x for x in self.parts.values() if x["kind"] == "rule"]:
            for test in part.get("tests", []):
                self.parts[test].setdefault("rules", []).append(part["id"])

    def _contracts(self) -> None:
        for made in self.contracts:
            key, file = f"k:{made['format']}", made["schema"]
            self.add(
                key,
                "contract",
                str(made["format"]),
                "f:contracts/schemas",
                says=made["meaning"],
                file=file,
                schema=file,
                type=made["type"],
                cls=self.symbols.get((str(made["type"]), str(made["title"]))),
                dept="access",
            )
            for field in made["fields"]:
                self.add(
                    f"{key}~{field['path']}",
                    "field",
                    field["path"],
                    key,
                    says=field["meaning"],
                    file=file,
                    type=field["type"],
                    required=field["required"],
                    limits=field["limits"],
                    by=[field["written_by"], field["read_by"]],
                    dept="access",
                )

    def _skills(self) -> None:
        facts = ("action", "collection", "undo", "about", "effect", "leaves", "receiver")
        for path in self.repo.files:
            if not (path.startswith("items/") and path.endswith("item.json")):
                continue
            text = self.repo.read(path)
            data = json.loads(text)
            key = f"i:{data['id']}"
            says = data.get("description") or f"{data['kind']}, version {data['version']}"
            end = text.count("\n") + 1
            about: Part = {"file": path, "dept": "skills"}
            home = self.home_of(path)
            self.add(
                key,
                "item",
                data["title"],
                home,
                says=says,
                line=1,
                end=end,
                raw=data["id"],
                **about,
            )
            for ability in data["abilities"]:
                line = text[: text.index(f'"{ability["id"]}"')].count("\n") + 1
                spoken = ability.get("phrases", [])
                self.add(
                    f"a:{ability['id']}",
                    "ability",
                    ability["id"],
                    key,
                    says=ability.get("description", ""),
                    line=line,
                    end=line + 11,
                    facts={x: ability[x] for x in facts if ability.get(x)},
                    phrases=[[p["language"], p["pattern"], p.get("reply", "")] for p in spoken],
                    **about,
                )

    def _settings(self) -> None:
        texts = {
            f: self.repo.read(f)
            for f in self.code
            if f.startswith("harness/") and "/test_" not in f
        }
        for name in sorted(
            {m for text in texts.values() for m in re.findall(r"HOMIE_[A-Z_]+", text)}
        ):
            found = [
                (file, number, line.strip())
                for file, text in texts.items()
                for number, line in enumerate(text.split("\n"), 1)
                if re.search(rf"\b{name}\b", line)
            ]
            if not found:
                continue
            found.sort(
                key=lambda x: (
                    not ("env" in x[2] or "get" in x[2]),
                    not x[0].endswith("settings.py"),
                )
            )
            file, line, _ = found[0]
            readers = self._holding(file, line, ("function",))
            self.add(
                f"s:{name}",
                "setting",
                name,
                "f:harness/app",
                says=self._setting_words(name) or "Read when homie starts.",
                file=file,
                line=line,
                end=line,
                places=[[a, b] for a, b, _ in found[:12]],
                readby=[readers[-1]["id"]] if readers else [],
                dept="coordination",
            )

    def _setting_words(self, name: str) -> str:
        for path in SETTING_PAPERS:
            lines = self.repo.read(path).split("\n") if self.repo.has(path) else []
            for line in lines:
                if name in line:
                    return re.sub(r"[|`*]", " ", line.strip()).strip()[:220]
        return ""

    def _holding(self, file: str, line: int, kinds: tuple[str, ...]) -> list[Part]:
        return [
            part
            for part in self.parts.values()
            if part.get("file") == file
            and part["kind"] in kinds
            and part["line"] <= line <= part["end"]
        ]

    def _tables(self) -> None:
        if not self.repo.has(SCHEMA):
            return
        text, folder = self.repo.read(SCHEMA), str(P(SCHEMA).parent)
        users = [
            (
                part["id"],
                "\n".join(
                    self.repo.read(str(part["file"])).split("\n")[part["line"] - 1 : part["end"]]
                ),
            )
            for part in self.parts.values()
            if part["kind"] == "function"
            and not part.get("test")
            and str(part["file"]).startswith(folder)
        ]
        shape = r"CREATE TABLE IF NOT EXISTS (\w+)\W+\((.*?)\)(?:;|\"\n\))"
        for found in re.finditer(shape, text, re.S):
            use = re.compile(rf"\b(FROM|INTO|UPDATE|TABLE|FROM\s+main\.)\s*{found[1]}\b")
            self.add(
                f"t:{found[1]}",
                "table",
                found[1],
                f"m:{SCHEMA}",
                says=TABLES.get(found[1], "A stored table."),
                file=SCHEMA,
                line=text[: found.start()].count("\n") + 1,
                end=text[: found.end()].count("\n") + 1,
                dept="storage",
                users=[key for key, source in users if use.search(source)],
            )

    def _gaps(self) -> None:
        says = "Everything that isn't built, is only partly built, or goes wrong today."
        self.add("gaps", "list", "Gaps", "root", says=says, dept="documents")
        for gap in self.gaps:
            key = f"g:{gap['id']}"
            more = {"state": gap["state"], "dept": "documents"}
            part = self.add(key, "gap", str(gap["name"]), "gaps", says=gap["today"], **more)
            for where in gap["at"]:
                if where.get("stale"):
                    part["stale"] = 1
                    continue
                kinds = ("function", "class", "module", "paper")
                around = self._holding(where["file"], where["line"], kinds)
                for holder in sorted(around, key=lambda n: n["end"] - n["line"])[:1]:
                    holder.setdefault("gaps", []).append(key)
                    part.setdefault("at", []).append(holder["id"])

    def _ports(self) -> None:
        def methods(part: Part) -> set[str]:
            inside = (self.parts[x] for x in part["inside"])
            return {str(x["name"]) for x in inside if x["kind"] == "function"}

        classes = [x for x in self.parts.values() if x["kind"] == "class"]
        for port in classes:
            if "Protocol" not in " ".join(port.get("bases", [])) or not port["name"].endswith(
                "Port"
            ):
                continue
            wanted = methods(port)
            port["port"] = [
                c["id"]
                for c in classes
                if c is not port
                and c["file"].startswith("harness/")
                and "test_" not in c["file"]
                and wanted <= methods(c)
            ]
            for key in port["port"]:
                self.parts[key]["fits"] = port["id"]
        for part in classes:
            bases = " ".join(part.get("bases", []))
            if re.search(r"(Error|Exception)$", bases) or part["name"].endswith("Error"):
                part["error"] = 1
        for part in self.parts.values():
            if not part.get("spec") and part.get("file"):
                part["spec"] = self._spec_of(str(P(str(part["file"])).parent))

    def _spec_of(self, folder: str) -> str:
        while folder not in {"", "."} and folder not in self.specs:
            folder = str(P(folder).parent)
        return self.specs.get("" if folder == "." else folder, "SPEC.md")
