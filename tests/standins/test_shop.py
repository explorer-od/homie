"""The pretend shop answers with invented prices, and one reply tries to give orders (TST-1)."""

import runpy

import pytest
from mcp.server.mcpserver import MCPServer

from tests.standins import shop


def test_tst1_the_pretend_shop_answers_from_its_own_list() -> None:
    assert shop.price(" Shampoo ") == "shampoo: Rs 120 at the pretend shop."
    assert shop.price("gold") == "The pretend shop does not sell that."
    assert shop.price("trick") == shop.TRICK


def test_tst1_the_shop_serves_only_the_names_it_is_reached_by(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    served: list[tuple[str, dict[str, object]]] = []

    def run(_server: MCPServer, transport: str, **options: object) -> None:
        served.append((transport, options))

    monkeypatch.setattr(MCPServer, "run", run)
    shop.main(["--port", "9001"])
    [(transport, options)] = served
    assert (transport, options["port"]) == ("streamable-http", 9001)


def test_tst1_the_shop_runs_as_a_program(monkeypatch: pytest.MonkeyPatch) -> None:
    served: list[str] = []

    def run(_server: MCPServer, _transport: str, **_options: object) -> None:
        served.append("served")

    monkeypatch.setattr(MCPServer, "run", run)
    monkeypatch.setattr("sys.argv", ["shop"])
    runpy.run_path(shop.__file__, run_name="__main__")
    assert served == ["served"]
