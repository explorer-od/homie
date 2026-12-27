"""Offline checks of the built data against the contracts and a running Homie server."""

import asyncio
import json
import re
import subprocess
import sys
from pathlib import Path

import aiohttp

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from contracts.generated.homie_request_1 import Request
from tests.journeys.test_shampoo import _ask, _free_port, _pair, _stop_server
from tests.standins.patch import PRESETS
from tests.standins.shop import price
from docs.walkthrough.build import record

DATA = Path("docs/walkthrough/build/data")


def read(name):
    return json.loads((DATA / (name + ".json")).read_text())


def test_recorded_outcomes():
    groups = {
        "done": "good already again undone only-light answer-lost engine-two shop-yes invented-ability",
        "unsupported": "skill-off skill-changed no-mic unknown",
        "ask": "two-match question shop-ask outside-orders",
        "refused": "shop-no",
        "failed": (
            "malformed stopping bad-pattern too-long needs-yes private note-full old-decision "
            "used-decision skill-swapped store-busy store-full store-unclear tool-unclear engine-limit "
            "engine-down engine-money"
        ),
    }
    expected = {key: status for status, keys in groups.items() for key in keys.split()}
    errors = {"wrong-key": 401, "removed": 401, "slowed": 429, "key-list-down": 503}
    runs = read("jobs") + read("routes")
    assert sorted(r["id"] for r in runs) == sorted([*expected, *errors])
    for run in runs:
        name, result = run["id"], run["result"]
        assert result["http"] == errors.get(name, 101), name
        if name in expected:
            assert [Answer.model_validate(a).status for a in result["sent"]] == [expected[name]], (
                name
            )
        for call in run["calls"]:
            file, line = call["at"].rsplit(":", 1)
            assert 0 < int(line) <= len(Path(file).read_text().splitlines()), call["at"]
    assert {r["id"] for r in read("loops")} == {r["id"] for r in read("jobs")}
    assert price("shampoo") in json.dumps(read("jobs"))
    assert not re.search(r"PAIR-[A-F0-9]{8}", json.dumps([runs, read("home"), read("loops")]))


def test_source_and_rule_links():
    for file, source in {**read("sources"), **read("tests")}.items():
        assert Path(file).read_text() == source, file
    for gap in read("gaps")["gaps"]:
        for place in gap["at"]:
            assert not place.get("stale"), gap["id"]


async def replay(session, url, codes, case, scene, patches):
    tokens = {}
    for label in {row["at"] for row in scene["said"]} | {"fridge", "kitchen"}:
        parts = patches[label]["parts"]
        if label != "phone":
            assert parts == list(PRESETS[label])
        code = codes["phone" if label == "phone" else case].pop()
        _, tokens[label] = await _pair(
            session, url, Pair(format="homie.pair/1", code=code, label=label, parts=parts)
        )

    async def send(label, text, number, language="en"):
        hello = Hello(format="homie.hello/1", working_parts=patches[label]["parts"], language="en")
        request = Request(
            format="homie.request/1", request_id=number, text=text, language=language, held=True
        )
        return await _ask(session, url, tokens[label], hello, request)

    if case == "each-list":
        for i, thing in enumerate(["Milk", "Soap", "Rice", "Salt"]):
            assert (await send("kitchen", thing + " is over", f"setup-{i}")).status == "done"

    async def compare(row):
        expected = row["answer"]
        language = {"kitchen": "mr", "nightstand": "hi"}[row["at"]] if case == "languages" else "en"
        actual = await send(row["at"], row["says"], expected["request_id"], language)
        if case == "undo-elsewhere" and row["at"] == "kitchen":
            assert actual.spoken == "I couldn't undo that."
            assert (await send("fridge", "show list", "before-owner-undo")).lines == ["Shampoo"]
        if row["at"] == "fridge":
            assert actual.spoken == ""
        if row["at"] == "bathroom":
            assert actual.shown == ""
        assert actual.language == row["raw"]["language"] == language
        assert actual.model_dump(mode="json", include=set(expected)) == expected, case

    if case == "two-at-once":
        await asyncio.gather(*(compare(row) for row in scene["said"]))
    else:
        for row in scene["said"]:
            await compare(row)
    final = await send("fridge", "show list", "final-read")
    outcomes = {
        "one": ["Shampoo"],
        "each-add": ["Eggs", "Milk", "Shampoo", "Tea"],
        "each-list": ["Milk", "Rice", "Salt", "Soap"],
        "same-thing": ["Shampoo"],
        "undo-elsewhere": [],
        "phone-asks": [],
        "both-hear": ["Rice"],
        "languages": ["चाय", "साखर"],
        "two-at-once": ["Milk", "Shampoo"],
    }
    assert sorted(final.lines) == outcomes[case], case
    assert sorted(final.lines) == sorted(scene["list"]), case


async def run_home(tmp_path):
    data = read("home")
    acts = data["acts"]
    assert set(acts) == {
        "languages",
        "one",
        "each-add",
        "each-list",
        "same-thing",
        "undo-elsewhere",
        "phone-asks",
        "both-hear",
        "two-at-once",
    }
    port = _free_port()
    url = f"http://127.0.0.1:{port}"
    env = {
        "HOMIE_HOST": "127.0.0.1",
        "HOMIE_PORT": str(port),
        "HOMIE_DATA_DIR": str(tmp_path / "data"),
        "HOMIE_MASTER_KEY": "walkthrough-test-fixture",
        "HOMIE_SWITCH_ON": "items/skills/lists/item.json",
    }
    args = [arg for case in acts for arg in ("--issue-code", case)]
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "harness.app",
            "--codes",
            "4",
            *args,
            "--approver-code",
            "phone-asks",
        ],
        env=env,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        codes = {case: [] for case in [*acts, "phone"]}
        while not codes["phone"]:
            line = await asyncio.to_thread(proc.stdout.readline)
            assert line, "Server stopped before pairing"
            if line.startswith(("PAIRING_CODE ", "APPROVER_CODE ")):
                fields = dict(part.split("=", 1) for part in line.split()[1:])
                codes["phone" if line.startswith("APPROVER") else fields["home"]].append(
                    fields["code"]
                )
        async with aiohttp.ClientSession() as session:
            for _ in range(100):
                try:
                    async with session.get(url + "/health") as response:
                        if response.status == 200:
                            break
                except aiohttp.ClientError:
                    pass
                await asyncio.sleep(0.05)
            for case, scene in acts.items():
                await replay(session, url, codes, case, scene, data["patches"])
    finally:
        _stop_server(proc)


def test_all_recorded_homes(tmp_path):
    asyncio.run(asyncio.wait_for(run_home(tmp_path), 90))


def test_offline_recording_matches_browser():
    fresh = record()
    loops = {loop["id"]: loop for loop in read("loops")}
    for name, key in (("routes", "routes"), ("jobs", "runs")):
        actual = {run["id"]: run for run in fresh[key]}
        for saved in read(name):
            case = saved["id"]
            run = actual[case]
            assert run["input"] == saved["input"], case
            assert run["result"]["http"] == saved["result"]["http"], case
            if run["result"]["http"] != 101:
                assert run["result"] == saved["result"], case
                assert not run["result"].get("sent"), case
                continue
            if name == "jobs":
                assert loops[case]["sent"] == saved["result"]["sent"][0], case

            def answers(item):
                return [
                    Answer.model_validate(a).model_dump(exclude={"receipt_id", "request_id"})
                    for a in item["result"]["sent"]
                ]

            assert answers(run) == answers(saved), case


def test_contract_catalog():
    contracts = read("contracts")
    schemas = set(Path("contracts/schemas").glob("*.schema.json"))
    assert {Path(c["schema"]) for c in contracts} == schemas
    for contract in contracts:
        schema = json.loads(Path(contract["schema"]).read_text())
        assert contract["format"] == schema["$id"]
        assert Path(contract["type"]).is_file()
        fields = {f["path"]: f for f in contract["fields"]}
        assert len(fields) == len(contract["fields"])
        pending = [("", schema)]
        while pending:
            prefix, parent = pending.pop()
            for key, definition in parent["properties"].items():
                path = prefix + key
                field = fields.pop(path)
                assert field["type"] == definition["type"]
                assert field["required"] == (key in parent.get("required", []))
                assert field["meaning"] == definition.get("description", "")
                assert field["limits"] == {
                    k: v
                    for k, v in definition.items()
                    if k not in {"type", "items", "description", "default", "title"}
                }, path
                if "properties" in definition.get("items", {}):
                    pending.append((path + "[].", definition["items"]))
        assert not fields
