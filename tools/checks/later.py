"""Checks that have nothing to look at yet, and fail once they should have."""

from tools.checks import formats, planned, repo
from tools.checks.result import Context, Finding, Result


def check_formats(context: Context) -> Result:
    """Check message formats once there are any."""
    return formats.check(context)


def check_journeys(context: Context) -> Result:
    """Ask for an end-to-end journey once there is server code."""
    paths = repo.files(context.root)
    if not any(p.startswith("harness/") and p.endswith(".py") for p in paths):
        return Result("journeys", not_applicable="no product code yet")
    if planned.waiting(context.root, "journeys"):
        due = planned.load(context.root)["journeys"]
        return Result("journeys", not_applicable=f"waiting until {due} ({planned.LIST})")
    journeys = [p for p in paths if p.startswith("tests/journeys/") and repo.is_test(p)]
    if journeys:
        return Result("journeys", examined=f"{len(journeys)} files, run with the tests")
    finding = Finding("CON-10", "tests/journeys", "product code but no journey", "add one")
    return Result("journeys", (finding,))
