"""Tests for 019 R1, R2, R3: unique patch names, disambiguation, and grant removal."""

import asyncio
import hashlib
import json
import threading
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from contracts.generated.homie_grant_1 import Grant
from contracts.generated.homie_hello_1 import Hello
from contracts.generated.homie_pair_1 import Pair
from harness.app.runtime import HomieRuntime
from harness.app.settings import Settings
from harness.app.test_engine_support import FIND, Trial
from harness.front_door.door import PATCHES, NameTakenError, VerifiedCaller
from harness.front_door.keys import HomeKeys
from harness.ports.clock import FakeClock

_HTTP_CONFLICT = 409
_HTTP_OK = 200


def _runtime(tmp_path: Path) -> HomieRuntime:
    return HomieRuntime(
        Settings(
            host="127.0.0.1",
            port=0,
            data_dir=tmp_path / "data",
            master_key="patch-names-019-key",
            bootstrap_home="home-a",
            named_homes=("home-b",),
        ),
        clock=FakeClock(1_700_000_000.0),
    )


def test_app_019_unique_patch_names_concurrent_reuse_and_cross_home(tmp_path: Path) -> None:
    """019 R2: case/space-insensitive uniqueness per home, concurrent race, reusable code."""
    rt = _runtime(tmp_path)
    c1 = rt.front_door.issue_code("home-a")
    c2 = rt.front_door.issue_code("home-a")
    barrier = threading.Barrier(2)
    results: list[str] = []

    def _attempt(code: str, label: str) -> None:
        barrier.wait()
        try:
            rt.front_door.pair(
                Pair(format="homie.pair/1", code=code, label=label, parts=["mic", "speaker"]),
                source=f"src-{code}",
            )
            results.append("ok")
        except NameTakenError:
            results.append("taken")

    t1 = threading.Thread(target=_attempt, args=(c1, "Fridge"))
    t2 = threading.Thread(target=_attempt, args=(c2, "  fridge "))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    assert sorted(results) == ["ok", "taken"]

    # The refused code is still usable for another name.
    c3 = rt.front_door.issue_code("home-a")
    try:
        rt.front_door.pair(
            Pair(format="homie.pair/1", code=c3, label="FRIDGE", parts=["mic", "speaker"]),
            source="src-3",
        )
        raise AssertionError("expected NameTakenError")
    except NameTakenError:
        pass
    paired = rt.front_door.pair(
        Pair(format="homie.pair/1", code=c3, label="Counter", parts=["mic", "speaker"]),
        source="src-3",
    )
    assert paired.patch_id.startswith("patch-")

    # Another home can still pair a patch named Fridge.
    other = rt.front_door.pair(
        Pair(
            format="homie.pair/1",
            code=rt.front_door.issue_code("home-b"),
            label="Fridge",
            parts=["mic", "speaker"],
        ),
        source="src-b",
    )
    assert other.home_id == "home-b"


def test_app_019_server_stamps_patch_name_and_disambiguates_existing_clashes(
    tmp_path: Path,
) -> None:
    """019 R1: server fills patch_name, ignores client values, and disambiguates clashes."""
    trial = Trial(tmp_path)
    home = trial.patch.home_id
    # Pair a second patch and simulate a pre-existing duplicate label in storage.
    code2 = trial.runtime.front_door.issue_code(home)
    p2 = trial.runtime.front_door.pair(
        Pair(format="homie.pair/1", code=code2, label="Counter", parts=["mic", "speaker"]),
        source="p2",
    )
    raw = trial.runtime.records.get_kv(home, PATCHES, p2.patch_id)
    assert raw is not None
    dup_data = {**json.loads(raw), "label": trial.patch.label}
    trial.runtime.records.put_kv(home, PATCHES, p2.patch_id, json.dumps(dup_data))

    name1 = trial.runtime.front_door.patch_display_name(home, trial.patch.patch_id)
    name2 = trial.runtime.front_door.patch_display_name(home, p2.patch_id)
    assert name1 != name2
    assert name1.startswith(f"{trial.patch.label} (#")
    assert name2.startswith(f"{trial.patch.label} (#")

    # Approval card carries server's disambiguated patch_name.
    trial.engine.script = [[(FIND, "soap")], "Rs 120."]
    assert trial.say("what does soap cost").waiting
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    assert asked.patch_name == name1

    # Client-supplied spoofed patch_name on approval reply is ignored; grant gets server name.
    yes_always = asked.model_copy(
        update={"decision": "yes", "lasts": "always", "patch_name": "SPOOFED"}
    )
    ans = trial.runtime.handle_approval(trial.phone, yes_always)
    assert ans.status == "done"
    [grant] = trial.runtime.desk.grants(trial.phone)
    assert grant.patch_name == name1
    assert grant.patch_name != "SPOOFED"


async def _ws_remove_patch(
    trial: Trial, home: str, tokens: tuple[str, str]
) -> tuple[int, dict[str, object], dict[str, object]]:
    p1_tok, p2_tok = tokens
    async with TestClient(TestServer(trial.runtime.web_app())) as client:
        dup_code = trial.runtime.front_door.issue_code(home)
        resp = await client.post(
            "/pair",
            json=Pair(
                format="homie.pair/1",
                code=dup_code,
                label=f" {trial.patch.label.upper()} ",
                parts=["mic"],
            ).model_dump(),
        )
        h1 = {"Authorization": f"Bearer {p1_tok}"}
        h2 = {"Authorization": f"Bearer {p2_tok}"}
        hello = Hello(format="homie.hello/1", working_parts=["screen"]).model_dump_json()
        async with (
            client.ws_connect("/ws", headers=h1) as ws1,
            client.ws_connect("/ws", headers=h2) as ws2,
        ):
            await ws1.send_str(hello)
            await ws2.send_str(hello)
            for ws in (ws1, ws2):
                for _ in range(3):
                    await ws.receive_json(timeout=2.0)
            assert trial.runtime.front_door.remove(home, trial.patch.patch_id)
            m1 = await ws1.receive_json(timeout=2.0)
            m2 = await ws2.receive_json(timeout=2.0)
            return resp.status, m1, m2


def test_app_019_removing_patch_ends_always_grant_after_restart_and_on_open_phones(
    tmp_path: Path,
) -> None:
    """019 R3: removing patch ends grants across restart and pushes stop to two open phones."""
    trial = Trial(tmp_path)
    home = trial.patch.home_id
    trial.engine.script = [[(FIND, "soap")], "Rs 120."]
    assert trial.say("what does soap cost").waiting
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    assert asked.patch_name == trial.patch.label
    trial.runtime.handle_approval(
        trial.phone, asked.model_copy(update={"decision": "yes", "lasts": "always"})
    )
    [grant] = trial.runtime.desk.grants(trial.phone)
    assert grant.patch_name == trial.patch.label
    tokens = tuple(
        trial.runtime.front_door.pair(
            Pair(
                format="homie.pair/1",
                code=trial.runtime.front_door.issue_code(home, approver=True),
                label=f"phone-{idx}",
                parts=["screen"],
            ),
            source=f"phone-{idx}",
        ).token
        for idx in (1, 2)
    )
    status, msg1, msg2 = asyncio.run(_ws_remove_patch(trial, home, (tokens[0], tokens[1])))
    assert status == _HTTP_CONFLICT
    g1, g2 = Grant.model_validate(msg1), Grant.model_validate(msg2)
    assert (g1.grant_id, g1.stopped, g2.grant_id, g2.stopped) == (
        grant.grant_id,
        True,
        grant.grant_id,
        True,
    )
    restarted = HomieRuntime(
        Settings(
            host="127.0.0.1",
            port=0,
            data_dir=trial.runtime.settings.data_dir,
            master_key=trial.runtime.settings.master_key,
            bootstrap_home=home,
        ),
        clock=FakeClock(1_700_000_010.0),
    )
    assert restarted.desk.grants(trial.phone) == []


def test_app_019_display_name_missing_patch_dangling_key_and_other_patch_grants(
    tmp_path: Path,
) -> None:
    """019 R1/R3: missing patch returns '', dangling key is skipped, other patch grants stay."""
    trial = Trial(tmp_path)
    home = trial.patch.home_id
    door = trial.runtime.front_door
    assert door.patch_display_name(home, "patch-missing") == ""
    # Dangling key in home_keys with no KEY_LIST entry is skipped cleanly.
    HomeKeys(trial.runtime.records).begin(home, "dangling-digest")
    assert door.patch_display_name(home, trial.patch.patch_id) == trial.patch.label

    # Removing one patch leaves another patch's active grant intact.
    other_tok = door.pair(
        Pair(
            format="homie.pair/1",
            code=door.issue_code(home),
            label="Counter",
            parts=["mic", "screen"],
        ),
        source="counter",
    ).token
    other = door.verify(other_tok, source="counter")
    trial.engine.script = [[(FIND, "soap")], "Rs 120."]
    assert trial.runtime.handle_request(other, trial.request("soap price", "r-o")).waiting
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    trial.runtime.handle_approval(
        trial.phone, asked.model_copy(update={"decision": "yes", "lasts": "always"})
    )
    assert door.remove(home, trial.patch.patch_id)
    remaining = trial.runtime.desk.grants(trial.phone)
    assert len(remaining) == 1
    assert remaining[0].patch_id == other.patch_id


def test_app_019_legacy_clashing_patches_with_shared_id_prefix_stay_distinguishable(
    tmp_path: Path,
) -> None:
    """019 R1: legacy same-name patches sharing a 4-char id prefix get distinct card/grant names."""
    trial = Trial(tmp_path)
    home = trial.patch.home_id
    door = trial.runtime.front_door
    ids = ("patch-abcd00000000", "patch-abcd11111111")
    callers: list[VerifiedCaller] = []
    for idx, pid in enumerate(ids):
        token = f"legacy-tok-{idx}"
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        saved = {"label": "Kitchen", "parts": ["mic", "screen"], "digest": digest}
        idx_val = json.dumps({"home_id": home, "patch_id": pid, "digest": digest})
        trial.runtime.records.put_kv(home, PATCHES, pid, json.dumps(saved))
        HomeKeys(trial.runtime.records).begin(home, digest)
        trial.runtime.records.put_kv("_system", "token_index", digest, idx_val)
        HomeKeys(trial.runtime.records).finish(home, digest, lambda _k: {})
        callers.append(door.verify(token, source=pid))

    n0 = door.patch_display_name(home, ids[0])
    n1 = door.patch_display_name(home, ids[1])
    assert n0 != n1
    assert n0.startswith("Kitchen (#abcd0")
    assert n1.startswith("Kitchen (#abcd1")

    trial.engine.script = [[(FIND, "soap")], [(FIND, "tea")], "Rs 120.", "Rs 80."]
    assert trial.runtime.handle_request(callers[0], trial.request("soap", "r-k0")).waiting
    assert trial.runtime.handle_request(callers[1], trial.request("tea", "r-k1")).waiting
    cards = trial.runtime.waiting_approvals(trial.phone)
    card_names = {c.patch_name for c in cards}
    assert card_names == {n0, n1}
    for card in cards:
        trial.runtime.handle_approval(
            trial.phone, card.model_copy(update={"decision": "yes", "lasts": "always"})
        )
    grant_names = {g.patch_name for g in trial.runtime.desk.grants(trial.phone)}
    assert grant_names == {n0, n1}
