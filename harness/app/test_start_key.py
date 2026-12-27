"""APP-1: a main key that does not open the data already stored stops the start by name."""

import asyncio
from pathlib import Path

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from harness.app import runtime as runtime_mod
from harness.app.settings import ConfigError

HTTP_OK = 200
KEY_A = "first-invented-main-key-0123"
KEY_B = "other-invented-main-key-4567"
STARTS_BEFORE_WRONG_KEY = 2


def _pair_over_http(app: web.Application, code: str) -> int:
    async def _pair() -> int:
        async with TestClient(TestServer(app)) as client:
            resp = await client.post(
                "/pair",
                json={"format": "homie.pair/1", "code": code, "label": "p-a", "parts": ["mic"]},
            )
            return resp.status

    return asyncio.run(_pair())


def test_app1_wrong_master_key_for_stored_data_stops_start_and_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    data_dir = tmp_path / "data"
    served: list[str] = []
    pair_status: list[int] = []

    def env(key: str) -> dict[str, str]:
        return {"HOMIE_DATA_DIR": str(data_dir), "HOMIE_MASTER_KEY": key}

    def pairing_serve(app: web.Application, *, host: str, port: int) -> None:
        served.append(f"{host}:{port}")
        code = capsys.readouterr().out.split("code=")[1].strip()
        pair_status.append(_pair_over_http(app, code))

    def plain_serve(_app: web.Application, *, host: str, port: int) -> None:
        served.append(f"{host}:{port}")

    # First start on an empty folder with key A, and one patch paired: data now exists.
    runtime_mod.run_cli(["--issue-code", "home-a"], env(KEY_A), serve=pairing_serve)
    assert pair_status == [HTTP_OK]

    # The same key starts again over that data and issues a code.
    runtime_mod.run_cli(["--issue-code", "home-a"], env(KEY_A), serve=plain_serve)
    assert "PAIRING_CODE home=home-a code=PAIR-" in capsys.readouterr().out
    assert len(served) == STARTS_BEFORE_WRONG_KEY

    # Another key is refused before serving or issuing a code, naming the setting only.
    with pytest.raises(ConfigError) as exc_info:
        runtime_mod.run_cli(["--issue-code", "home-a"], env(KEY_B), serve=plain_serve)
    message = str(exc_info.value)
    assert "HOMIE_MASTER_KEY" in message
    assert KEY_B not in message
    assert KEY_A not in message
    out, err = capsys.readouterr()
    assert "PAIRING_CODE" not in out
    assert KEY_B not in out + err
    assert len(served) == STARTS_BEFORE_WRONG_KEY
