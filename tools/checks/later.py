"""Checks that have nothing to look at yet, and fail once they should have."""

from tools.checks import repo
from tools.checks.result import Context, Finding, Result


def check_formats(context: Context) -> Result:
    schemas = [p for p in repo.files(context.root) if p.endswith(".schema.json")]
    if not schemas:
        return Result("formats", not_applicable="no schemas yet")
    fix = "build the compatibility check (spec 001) before adding a schema"
    finding = Finding("CON-12", schemas[0], "nothing checks old versions still work", fix)
    return Result("formats", (finding,))


def check_journeys(context: Context) -> Result:
    paths = repo.files(context.root)
    if not any(p.startswith("harness/") and p.endswith(".py") for p in paths):
        return Result("journeys", not_applicable="no product code yet")
    journeys = [p for p in paths if p.startswith("tests/journeys/") and repo.is_test(p)]
    if journeys:
        return Result("journeys", examined=f"{len(journeys)} files, run with the tests")
    finding = Finding("CON-10", "tests/journeys", "product code but no journey", "add one")
    return Result("journeys", (finding,))
