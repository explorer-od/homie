"""The approving phone over the real socket, and the owner's commands for a trial (APP-1, HAR-3)."""

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest
from aiohttp.test_utils import TestClient, TestServer

from harness.app.keys import ConfigError
from harness.app.runtime import run_cli
from harness.app.test_engine_support import FIND, HOME, SHOP, Trial


async def _over_the_socket(trial: Trial) -> list[dict[str, Any]]:
    door = trial.runtime.front_door
    code = door.issue_code(HOME, approver=True)
    pairing = {"format": "homie.pair/1", "code": code, "label": "phone", "parts": ["screen"]}
    async with TestClient(TestServer(trial.runtime.web_app())) as client:
        creds: dict[str, Any] = await (await client.post("/pair", json=pairing)).json()
        headers = {"Authorization": f"Bearer {creds['token']}"}
        async with client.ws_connect("/ws", headers=headers) as ws:
            hello = {"format": "homie.hello/1", "request_id": "h1", "working_parts": ["screen"]}
            await ws.send_json(hello)
            asked: dict[str, Any] = json.loads(await ws.receive_str())
            for _ in range(2):
                await ws.receive_str()
            await ws.send_json(asked | {"decision": "yes"})
            return [asked, json.loads(await ws.receive_str())]


def test_har3_a_phone_is_shown_what_waits_and_answers_over_the_socket(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "shampoo")], "It costs Rs 120."]
    trial.say("what does shampoo cost there")
    asked, answer = asyncio.run(_over_the_socket(trial))
    assert (asked["format"], asked["details"]) == ("homie.approval/1", "shampoo")
    assert (answer["status"], answer["shown"]) == ("done", "It costs Rs 120.")


def test_app1_a_yes_after_the_engine_is_switched_off_fails_plainly(tmp_path: Path) -> None:
    trial = Trial(tmp_path)
    trial.engine.script = [[(FIND, "shampoo")]]
    trial.say("what does shampoo cost there")
    [asked] = trial.runtime.waiting_approvals(trial.phone)
    later = Trial(tmp_path / "later", kind="off", store=trial.store)
    yes = asked.model_copy(update={"decision": "yes"})
    assert later.runtime.handle_approval(trial.phone, yes).status == "failed"


def test_app1_trial_and_approver_codes_come_from_the_command_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    item = tmp_path / "shop.json"
    item.write_text(SHOP.model_dump_json(), encoding="utf-8")
    data = tmp_path / "data"
    env = {"HOMIE_DATA_DIR": str(data), "HOMIE_MASTER_KEY": "a-key-for-tests-only"}
    served: list[object] = []

    def serve(app: object, **_: object) -> None:
        served.append(app)

    args = ["--make-trial", "--issue-code", HOME, "--approver-code", HOME]
    run_cli(args, env | {"HOMIE_SWITCH_ON": str(item)}, serve=serve)
    printed = capsys.readouterr().out
    assert "APPROVER_CODE home=home-trial code=PAIR-" in printed
    assert f"ABILITY {FIND} about=home effect=looks leaves=yes receiver=demo shop" in printed
    run_cli(["--make-trial"], env, serve=serve)
    run_cli(["--home", HOME, "--switch-on", SHOP.id], env)
    assert f"ABILITY {FIND}" in capsys.readouterr().out
    assert served
    used = {"HOMIE_DATA_DIR": str(tmp_path / "used"), "HOMIE_MASTER_KEY": env["HOMIE_MASTER_KEY"]}
    run_cli(["--issue-code", HOME], used, serve=serve)
    with pytest.raises(ConfigError, match="empty"):
        run_cli(["--make-trial"], used, serve=serve)
