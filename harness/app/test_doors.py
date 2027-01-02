"""The patch door in the whole program (020 R4, APP-1)."""

import asyncio
import io
import json
import os
import re
import signal
import socket
import ssl
import subprocess
import sys
import urllib.request
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import aiohttp
import pytest
from aiohttp import web

from harness.app import doors
from harness.app.keys import ConfigError
from harness.app.settings import load_settings

ROOT = Path(__file__).resolve().parents[2]
KEY = "a-main-key-for-tests-only"
HTTP_OK = 200
HOMES = ("one", "two")
DOOR_PORT = 8443


def free_port() -> int:
    with socket.socket() as found:
        found.bind(("127.0.0.1", 0))
        return int(found.getsockname()[1])


def environment(folder: Path, **more: str) -> dict[str, str]:
    return {"HOMIE_DATA_DIR": str(folder), "HOMIE_MASTER_KEY": KEY} | more


@contextmanager
def started(folder: Path, port: int, patch_port: int) -> Generator[dict[str, str]]:
    """The real program, with two homes. Gives the codes, the door and its fingerprint."""
    env = environment(folder, HOMIE_PORT=str(port), HOMIE_PATCH_PORT=str(patch_port))
    command = [sys.executable, "-m", "harness.app", "--issue-code", "one", "--issue-code", "two"]
    with subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True) as run:
        assert run.stdout is not None
        try:
            said: dict[str, str] = {}
            while "door" not in said:
                line = run.stdout.readline()
                assert line, "the server stopped"
                if found := re.match(r"PAIRING_CODE home=(\w+) code=(\S+)", line):
                    said[found[1]] = found[2]
                if found := re.match(r"PATCH_DOOR port=(\d+) fingerprint=([0-9a-f]{64})$", line):
                    said |= {"door": found[1], "fingerprint": found[2]}
            yield said
        finally:
            run.send_signal(signal.SIGTERM)
            assert run.wait(15) == 0


async def paired(port: int, fingerprint: str, code: str) -> str:
    """Pair as a patch does, and give its id."""
    body = {"format": "homie.pair/1", "code": code, "label": "Door", "parts": ["screen"]}
    pin = aiohttp.Fingerprint(bytes.fromhex(fingerprint))
    async with aiohttp.ClientSession() as patch:
        for _ in range(200):
            try:
                answer = await patch.post(f"https://127.0.0.1:{port}/pair", json=body, ssl=pin)
            except aiohttp.ClientConnectorError:
                await asyncio.sleep(0.05)
                continue
            assert answer.status == HTTP_OK
            return str((await answer.json())["patch_id"])
    raise AssertionError("the door never opened")


def test_app1_patches_of_two_homes_join_and_find_the_same_door_after_a_restart(
    tmp_path: Path,
) -> None:
    port, patch_port = free_port(), free_port()
    with started(tmp_path, port, patch_port) as said:
        assert said["door"] == str(patch_port)
        ids = [asyncio.run(paired(patch_port, said["fingerprint"], said[home])) for home in HOMES]
        assert len(set(ids)) == len(HOMES)
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as health:
            assert json.load(health) == {"status": "ok"}
        first = said["fingerprint"]
    with started(tmp_path, port, patch_port) as said:
        assert said["fingerprint"] == first


class Listener(io.StringIO):
    """An output that tries both doors when the server says something, and then stops it."""

    def __init__(self, *ports: int) -> None:
        super().__init__()
        self.ports = ports

    def write(self, text: str) -> int:
        """Somebody who reads the line may come at once."""
        for port in self.ports:
            socket.create_connection(("127.0.0.1", port), timeout=5).close()
        os.kill(os.getpid(), signal.SIGTERM)
        return super().write(text)


def test_app1_the_start_names_the_door_only_once_both_are_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    port, patch_port = free_port(), free_port()
    settings = load_settings(environment(tmp_path) | {"HOMIE_PORT": str(port)})
    serve = doors.serving(replace(settings, patch_port=patch_port))
    output = Listener(port, patch_port)
    monkeypatch.setattr(sys, "stdout", output)

    serve(web.Application(), host="127.0.0.1", port=port)

    assert output.getvalue().startswith(f"PATCH_DOOR port={patch_port} fingerprint=")


def test_app1_without_a_patch_port_there_is_no_patch_door(tmp_path: Path) -> None:
    settings = load_settings(environment(tmp_path))
    assert settings.patch_port == 0
    assert doors.serving(settings) is web.run_app
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("bad", ["8080", "0", "65536", "-1", "door"])
def test_app1_a_patch_port_that_cannot_work_stops_the_start(tmp_path: Path, bad: str) -> None:
    with pytest.raises(ConfigError, match="HOMIE_PATCH_PORT must"):
        load_settings(environment(tmp_path, HOMIE_PATCH_PORT=bad))


def test_app1_the_patch_port_may_stand_in_the_settings_file(tmp_path: Path) -> None:
    file = tmp_path / "homie.toml"
    file.write_text("patch_port = 8443\n")
    env = environment(tmp_path / "data", HOMIE_CONFIG_FILE=str(file))
    assert load_settings(env).patch_port == DOOR_PORT

    file.write_text('patch_port = "8443"\n')
    with pytest.raises(ConfigError, match="patch_port"):
        load_settings(env)


def test_app1_an_identity_that_cannot_be_opened_stops_the_start(tmp_path: Path) -> None:
    settings = load_settings(environment(tmp_path, HOMIE_PATCH_PORT="8443"))
    doors.serving(settings)
    (made,) = tmp_path.iterdir()
    made.write_text("damaged")

    with pytest.raises(ConfigError, match="patch door"):
        doors.serving(settings)
    with pytest.raises(ssl.SSLError):
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(made)
