"""Grants persistence, revocation and atomic job claiming (006 T05, RUN-3, R3/R7/R8)."""

import threading

from harness.gate.gate import Gate
from harness.gate.wider import PatchOwners
from harness.ports.tools import FakeTools
from harness.runner.job_types import JobParts, ReplyOptions
from harness.runner.jobs import Jobs
from harness.runner.runner import Runner
from harness.runner.test_jobs_support import FIND, World

SHARED = PatchOwners(personal=False, people=("asha", "ravi"), admin="admin")
HERS = PatchOwners(personal=True, people=("asha",), admin="admin")


def _owned_world(
    owners: PatchOwners = SHARED,
    *,
    target: str = "http://shop-a.local/mcp",
) -> World:
    world = World()
    world.tools.targets["demo"] = target
    world.tools.replies[("demo", "find")] = "Rs 120"
    _rebuild_with_owners(world, owners)
    return world


def _rebuild_with_owners(world: World, owners: PatchOwners | None) -> Jobs:
    gate = Gate(world.registry, reviewed_tools=world.reviewed_tools)
    runner = Runner(world.records, world.registry, world.clock, tools=world.tools)
    parts = JobParts(
        world.records,
        world.registry,
        gate,
        runner,
        world.engine,
        world.clock,
        patch_owners=lambda _h, _p: owners,
    )
    world.jobs = Jobs(parts, world.config)
    return world.jobs


def test_run3_two_claimants_one_winner() -> None:
    """When two phones race to claim a shared-patch job, one wins and stale prompts clear."""
    world = _owned_world(SHARED)
    world.engine.script = [[(FIND, "shampoo")], "Rs 120"]
    asked = world.ask("req-race")
    assert asked.status == "waiting"

    # Both eligible members see the prompt with only "once" offered before claiming.
    assert [a.approval_id for a in world.jobs.pending("home-a", person="asha")] == [
        asked.approval_id
    ]
    assert [a.approval_id for a in world.jobs.pending("home-a", person="ravi")] == [
        asked.approval_id
    ]
    assert world.jobs.pending("home-a", person="asha")[0].offers == ["once"]
    assert world.jobs.pending("home-a", person="admin")[0].offers == ["once", "until", "always"]
    assert world.jobs.pending("home-a", person="outsider") == []

    barrier = threading.Barrier(2)
    results: dict[str, str] = {}

    def try_claim(person: str) -> None:
        barrier.wait()
        results[person] = world.jobs.claim("home-a", asked.job_id, person=person)

    t1 = threading.Thread(target=try_claim, args=("asha",))
    t2 = threading.Thread(target=try_claim, args=("ravi",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert sorted(results.values()) == ["claimed", "taken"]
    winner = next(p for p, r in results.items() if r == "claimed")
    loser = next(p for p, r in results.items() if r == "taken")

    # Re-claiming by the winner is idempotent; loser is told it's taken; outsider is refused.
    assert world.jobs.claim("home-a", asked.job_id, person=winner) == "already_yours"
    assert world.jobs.claim("home-a", asked.job_id, person=loser) == "taken"
    assert world.jobs.claim("home-a", asked.job_id, person="outsider") == "not_allowed"
    assert world.jobs.claim("home-a", "missing-job", person=winner) == "not_found"

    # Stale prompts on other phones (including loser and admin) are invalidated.
    assert world.jobs.pending("home-a", person=loser) == []
    assert world.jobs.pending("home-a", person="admin") == []
    assert [a.approval_id for a in world.jobs.pending("home-a", person=winner)] == [
        asked.approval_id
    ]
    assert (
        world.jobs.answer("home-a", asked.approval_id, yes=True, reply=ReplyOptions(person=loser))
        is None
    )

    # Winner answers and completes the job privately.
    done = world.jobs.answer(
        "home-a", asked.approval_id, yes=True, reply=ReplyOptions(person=winner)
    )
    assert done is not None
    assert done.status == "finished"
    assert done.claimed_by == winner


def test_run3_claim_with_queued_answer() -> None:
    """Rechecking routing before queued-answer delivery never leaks a claimed job to the patch."""
    world = _owned_world(SHARED)
    world.engine.script = [[(FIND, "shampoo")], "Rs 120"]
    asked = world.ask("req-queued")
    assert asked.status == "waiting"

    # Before claiming, delivery goes to the originating shared patch.
    assert world.jobs.deliverable_to("home-a", asked.job_id, "patch-home-a") is True
    assert world.jobs.deliverable_to("home-a", asked.job_id, "other-patch") is False

    # Answering with claim=True claims atomically and keeps the answer off the shared patch.
    done = world.jobs.answer(
        "home-a", asked.approval_id, yes=True, reply=ReplyOptions(person="asha", claim=True)
    )
    assert done is not None
    assert done.status == "finished"
    assert done.claimed_by == "asha"

    # Rechecking routing immediately before queued delivery refuses the shared patch.
    assert world.jobs.deliverable_to("home-a", asked.job_id, "patch-home-a") is False
    assert world.jobs.deliverable_to("home-a", asked.job_id, "patch-home-a", person="ravi") is False
    assert world.jobs.deliverable_to("home-a", asked.job_id, "patch-home-a", person="asha") is True
    assert world.jobs.deliverable_to("home-a", "missing-job", "patch-home-a") is False

    # Persisted claim survives restart too.
    restarted = world.restart()
    _rebuild_with_owners(world, SHARED)
    del restarted
    assert world.jobs.deliverable_to("home-a", asked.job_id, "patch-home-a") is False
    assert world.jobs.deliverable_to("home-a", asked.job_id, "patch-home-a", person="asha") is True


def test_run3_stopped_grant_after_restart() -> None:
    """A wider yes runs without asking until stopped, and the stop holds after a restart."""
    world = _owned_world(SHARED)
    world.engine.script = [[(FIND, "shampoo")], "Rs 120"]
    asked = world.ask("req-g1")
    assert asked.status == "waiting"

    # Non-admin trying to widen gets no grant; admin saying always creates a durable grant.
    done = world.jobs.answer(
        "home-a", asked.approval_id, yes=True, reply=ReplyOptions(person="admin", lasts="always")
    )
    assert done is not None
    assert done.status == "finished"

    grants = world.jobs.grants("home-a")
    assert len(grants) == 1
    grant_id = grants[0].grant_id
    assert grants[0].granted_by == "admin"
    assert grants[0].stopped is False

    # Next request runs without asking because the grant is current.
    world.engine.script = [[(FIND, "soap")], "Rs 60"]
    auto = world.ask("req-g2")
    assert auto.status == "finished"
    assert [c[2] for c in world.tools.calls] == ["shampoo", "soap"]

    # Non-admin member cannot stop the admin's shared-patch grant.
    assert world.jobs.stop_grant("home-a", grant_id, person="asha") is False
    assert world.jobs.stop_grant("home-a", "missing-grant", person="admin") is False

    # Admin stops the grant; after restart, Homie asks again.
    assert world.jobs.stop_grant("home-a", grant_id, person="admin") is True
    assert world.jobs.grants("home-a") == []
    assert len(world.jobs.grants("home-a", include_stopped=True)) == 1

    world.restart()
    _rebuild_with_owners(world, SHARED)
    world.engine.script = [[(FIND, "conditioner")], "Rs 180"]
    asked_again = world.ask("req-g3")
    assert asked_again.status == "waiting"


def test_run3_same_alias_new_endpoint() -> None:
    """Rebinding a connection alias to a new endpoint invalidates a stored wider yes."""
    world = _owned_world(SHARED, target="http://shop-a.local/mcp")
    world.engine.script = [[(FIND, "shampoo")], "Rs 120"]
    asked = world.ask("req-ep1")
    assert asked.status == "waiting"
    done = world.jobs.answer(
        "home-a", asked.approval_id, yes=True, reply=ReplyOptions(person="admin", lasts="always")
    )
    assert done is not None
    assert done.status == "finished"

    # Same alias, same endpoint -> runs without asking.
    world.engine.script = [[(FIND, "soap")], "Rs 60"]
    assert world.ask("req-ep2").status == "finished"

    # Rebind alias "demo" to a new endpoint and restart -> stored grant no longer matches.
    rebound = FakeTools()
    rebound.targets["demo"] = "http://shop-b.local/mcp"
    rebound.replies[("demo", "find")] = "hijacked"
    world.tools = rebound
    world.restart()
    _rebuild_with_owners(world, SHARED)

    world.engine.script = [[(FIND, "oil")], "Rs 90"]
    asked_again = world.ask("req-ep3")
    assert asked_again.status == "waiting"
    assert rebound.calls == []


def test_run3_edge_cases_for_grants_offers_and_personal_patch_claims() -> None:
    """Member widening makes no grant, disabled item offers none, personal patch refuses claim."""
    world = _owned_world(SHARED)
    world.engine.script = [[(FIND, "shampoo")], "Rs 120"]
    asked = world.ask("req-edge-1")
    # Non-admin requesting lasts="always" runs once but creates no wider grant.
    done = world.jobs.answer(
        "home-a", asked.approval_id, yes=True, reply=ReplyOptions(person="asha", lasts="always")
    )
    assert done is not None
    assert world.jobs.grants("home-a") == []

    # Switching off the item while an approval waits yields empty offers.
    world.engine.script = [[(FIND, "soap")], "Rs 60"]
    assert world.ask("req-edge-2").status == "waiting"
    world.registry.switch_off("home-a", "demo.shop")
    assert world.jobs.pending("home-a", person="admin")[0].offers == []

    # On a personal patch, claim=True is refused; trusted stop_grant with empty person works.
    personal = _owned_world(HERS)
    personal.engine.script = [[(FIND, "brush")], "Rs 40"]
    p_ask = personal.ask("req-edge-3")
    assert (
        personal.jobs.answer(
            "home-a", p_ask.approval_id, yes=True, reply=ReplyOptions(person="asha", claim=True)
        )
        is None
    )
    p_done = personal.jobs.answer(
        "home-a", p_ask.approval_id, yes=True, reply=ReplyOptions(person="asha", lasts="always")
    )
    assert p_done is not None
    gid = personal.jobs.grants("home-a")[0].grant_id
    assert personal.jobs.stop_grant("home-a", gid) is True


def test_run3_revoked_claimant_cannot_answer() -> None:
    """A former claimant who lost eligibility sees no prompt, cannot answer, and runs zero tools."""
    world = _owned_world(SHARED)
    world.engine.script = [[(FIND, "shampoo")], "Rs 120"]
    asked = world.ask("req-revoked-claim")
    assert asked.status == "waiting"
    assert world.jobs.claim("home-a", asked.job_id, person="asha") == "claimed"

    # Asha is removed from this shared patch; only ravi and admin remain.
    reduced = PatchOwners(personal=False, people=("ravi",), admin="admin")
    _rebuild_with_owners(world, reduced)

    assert world.jobs.pending("home-a", person="asha") == []
    assert world.jobs.pending("home-a", person="ravi") == []
    assert (
        world.jobs.answer("home-a", asked.approval_id, yes=True, reply=ReplyOptions(person="asha"))
        is None
    )
    assert world.jobs.deliverable_to("home-a", asked.job_id, "patch-home-a", person="asha") is False
    assert world.tools.calls == []


def test_run3_reused_name_after_restart() -> None:
    """A new member reusing the same display name after restart cannot inherit a prior claim."""
    world = _owned_world(SHARED)
    world.engine.script = [[(FIND, "shampoo")], "Rs 120"]
    asked = world.ask("req-reused-name")
    assert asked.status == "waiting"
    assert world.jobs.claim("home-a", asked.job_id, person="asha", membership="mem-asha-1") == (
        "claimed"
    )

    # Restart: a second phone with the same display name 'asha' has membership 'mem-asha-2'.
    _rebuild_with_owners(world, SHARED)
    assert world.jobs.pending("home-a", person="asha", membership="mem-asha-2") == []
    assert (
        world.jobs.answer(
            "home-a",
            asked.approval_id,
            yes=True,
            reply=ReplyOptions(person="asha", membership="mem-asha-2"),
        )
        is None
    )
    assert (
        world.jobs.deliverable_to(
            "home-a", asked.job_id, "patch-home-a", person="asha", membership="mem-asha-2"
        )
        is False
    )
    assert world.tools.calls == []

    # Original membership can still see and deliver cleanly, and a second home is unaffected.
    assert [
        a.approval_id for a in world.jobs.pending("home-a", person="asha", membership="mem-asha-1")
    ] == [asked.approval_id]
    assert world.jobs.pending("home-b", person="asha", membership="mem-asha-1") == []
