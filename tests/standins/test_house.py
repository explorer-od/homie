"""One window for a whole home, through the real start command (TST-1)."""

import asyncio
import io
import os
import runpy
import socket
import subprocess
import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.standins.house import run_house_async
from tests.standins.patch import run_standin_cli_async

ROOT = Path(__file__).resolve().parents[2]
ITEM = ROOT / "items" / "skills" / "lists" / "item.json"
# Once at the start, then once for the unknown patch and once for a patch with no words.
HELP_SHOWN = 3


@contextmanager
def _server(
    data: Path, codes: int, started: list[subprocess.Popen[str]] | None = None
) -> Generator[tuple[str, list[str]]]:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {
        "PATH": os.environ["PATH"],
        "PYTHONUNBUFFERED": "1",
        "HOMIE_DATA_DIR": str(data),
        "HOMIE_PORT": str(port),
        "HOMIE_MASTER_KEY": "k7Qm2Xv9Lp4Rt8Wn3Bz6Hd1Fs5Jc0Ya",
        "HOMIE_SWITCH_ON": str(ITEM),
    }
    command = [sys.executable, "-m", "harness.app", "--issue-code", "home-a", "--codes", str(codes)]
    with subprocess.Popen(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, text=True) as server:
        if started is not None:
            started.append(server)
        try:
            assert server.stdout is not None
            found = [server.stdout.readline().split("code=")[1].strip() for _ in range(codes)]
            for _ in range(100):
                with socket.socket() as probe:
                    if probe.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.1)
            yield f"http://127.0.0.1:{port}", found
        finally:
            server.terminate()


def test_tst1_four_patches_share_a_home_in_three_languages(tmp_path: Path) -> None:
    out = io.StringIO()
    lines = [
        "bathroom shampoo is over",
        "kitchen mr साखर संपली",
        "nightstand hi चाय खत्म हो गई",
        "fridge show list",
        "garage show list",
        "fridge",
        "",
    ]
    with _server(tmp_path, 4) as (url, codes):
        argv = ["--url", url]
        for code in codes:
            argv += ["--code", code]
        asyncio.run(run_house_async(argv, lines=lines, out=out))

    said = out.getvalue()
    listed = said.split("fridge: ")[1]
    assert all(word in listed for word in ["shampoo", "साखर", "चाय"])
    assert "साखर यादीत जोडले" in said
    assert said.count("type: ") == HELP_SHOWN


def test_tst1_the_house_needs_four_codes() -> None:
    with pytest.raises(SystemExit):
        asyncio.run(
            run_house_async(["--url", "http://x", "--code", "a"], lines=[], out=io.StringIO())
        )


@pytest.mark.parametrize(("language", "words"), [("mr", "साखर संपली"), ("hi", "चाय खत्म हो गई")])
def test_tst1_one_standin_can_speak_another_language(
    tmp_path: Path, language: str, words: str
) -> None:
    out = io.StringIO()
    with _server(tmp_path, 1) as (url, codes):
        argv = ["bathroom", "--url", url, "--code", codes[0], "--language", language]
        asyncio.run(run_standin_cli_async(argv, lines=[words], out=out))

    assert "[done]" in out.getvalue(), out.getvalue()


def test_tst1_a_server_that_has_stopped_is_reported_and_the_house_carries_on(
    tmp_path: Path,
) -> None:
    out = io.StringIO()
    started: list[subprocess.Popen[str]] = []
    with _server(tmp_path, 4, started) as (url, codes):

        def typed() -> Generator[str]:
            started[0].terminate()
            started[0].wait(timeout=10)
            yield "bathroom shampoo is over"
            yield "fridge show list"

        argv = ["--url", url, *(part for code in codes for part in ("--code", code))]
        asyncio.run(run_house_async(argv, lines=typed(), out=out))

    assert "bathroom: no answer. Is the server running?" in out.getvalue()
    assert "fridge: no answer. Is the server running?" in out.getvalue()


def test_tst1_the_house_runs_as_a_command(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["house"])
    monkeypatch.delitem(sys.modules, "tests.standins.house", raising=False)

    with pytest.raises(SystemExit):
        runpy.run_module("tests.standins.house", run_name="__main__")
