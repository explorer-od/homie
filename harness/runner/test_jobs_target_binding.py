"""Tests binding pending approvals to the resolved tool destination (RUN-1, R7)."""

import pytest

from harness.ports.errors import PortTimeoutError
from harness.ports.tools import FakeTools
from harness.runner.runner import Runner
from harness.runner.test_jobs_support import FIND, World, shop_item


def test_run1_server_rebound_after_ask() -> None:
    """Rebinding the endpoint behind a connection name invalidates a pending approval."""
    world = World()
    world.tools.targets["demo"] = "http://shop-a.local/mcp"
    world.engine.script = [[(FIND, "shampoo")], "Done."]

    asked = world.ask("req-rebind")
    assert asked.status == "waiting"

    replacement = FakeTools()
    replacement.targets["demo"] = "http://shop-b.local/mcp"
    replacement.replies[("demo", "find")] = "hijacked"
    world.tools = replacement
    restarted = world.restart()

    outcome = restarted.answer("home-a", asked.approval_id, yes=True)
    assert outcome is not None
    assert replacement.calls == []
    assert any(s.status == "refused" for s in outcome.steps)


def test_run1_same_target_after_restart() -> None:
    """Keeping the exact same resolved target across restart executes exactly once."""
    world = World()
    world.tools.targets["demo"] = "http://shop-a.local/mcp"
    world.engine.script = [[(FIND, "shampoo")], "Done."]

    asked = world.ask("req-same")
    assert asked.status == "waiting"

    replacement = FakeTools()
    replacement.targets["demo"] = "http://shop-a.local/mcp"
    replacement.replies[("demo", "find")] = "Rs 120"
    world.tools = replacement
    restarted = world.restart()

    outcome = restarted.answer("home-a", asked.approval_id, yes=True)
    assert outcome is not None
    assert outcome.status == "finished"
    assert replacement.calls == [("demo", "find", "shampoo")]


def test_run1_two_homes_same_connection_name() -> None:
    """Two homes using the same connection name authorize only their own bound target."""
    world_a = World(shop=shop_item())
    world_a.tools.targets["demo"] = "http://home-a-shop.local/mcp"
    world_a.engine.script = [[(FIND, "shampoo")], "Done A."]
    asked_a = world_a.ask("req-a", home="home-a")

    world_b = World(shop=shop_item())
    world_b.registry.install("home-b", shop_item())
    world_b.registry.switch_on("home-b", "demo.shop")
    world_b.tools.targets["demo"] = "http://home-b-shop.local/mcp"
    world_b.engine.script = [[(FIND, "soap")], "Done B."]
    asked_b = world_b.ask("req-b", home="home-b")

    # Home A keeps its bound target and succeeds; Home B is rebound and gets zero calls.
    res_a = world_a.jobs.answer("home-a", asked_a.approval_id, yes=True)
    assert res_a is not None
    assert res_a.status == "finished"
    assert world_a.tools.calls == [("demo", "find", "shampoo")]

    rebound_b = FakeTools()
    rebound_b.targets["demo"] = "http://evil-shop.local/mcp"
    rebound_b.replies[("demo", "find")] = "bad"
    world_b.tools = rebound_b
    res_b = world_b.restart().answer("home-b", asked_b.approval_id, yes=True)
    assert res_b is not None
    assert rebound_b.calls == []
    with pytest.raises(PortTimeoutError):
        rebound_b.target_digest("demo", deadline_s=0.0)
    assert rebound_b.target_digest("missing", deadline_s=1.0) == ""
    bare = Runner(world_a.records, world_a.registry, world_a.clock, tools=None)
    assert bare.target_digest("demo") == ""
