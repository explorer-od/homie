# Primary agent handoff

Start from the isolated working tree on `012/tellback-review-fixes`, based on `012/T00-tellback-prototype` at 39c2a8e. Changes are staged locally. Transfer the supplied patch from the repository root with `git apply --check tellback-changes.patch` followed by `git apply tellback-changes.patch`. The patch contains source, metadata, tests and these documents. The original review clone is clean.

## Integration order

1. Review the original observations and remaining decisions in TELLBACK-FEEDBACK.md. Keep the user's wish intact. This change strengthens assertions around the existing six examples.
2. Review the generic toolkit and its metadata contract in tellback/README.md. The language registry chooses discovery. The test runner emits actual calls. The project metadata owns the story labels, display wording and effect interpretation. Homie-specific integration tests moved to tests/test_tellback_homie.py. Include that path in test selection.
3. Review the Homie response change in harness/app/answers.py independently. Uncertain writes retain the existing failed wire status and receive the localized uncertainty sentence. Check compatibility with clients before changing that status.
4. The Python adapter is the built-in syntax integration. The JavaScript example is a real execution test for the metadata interface. It needs Node and supplies its own recorder. Full JavaScript discovery, Scala, Java and other syntax adapters remain future work.

## Verify locally

Use the project's existing environment with the locked dependencies. Loopback access is required for server tests.

```sh
uv run pytest -q tellback tests/test_tellback_homie.py harness/app/test_shampoo_is_over.py
uv run python -m tellback check
uv run python -m tellback export ../tellback-page.html --verify
uv run python -m tellback open --port 8791
```

Run the scenario, edit a skill reply, observe all six stale and one failure after automatic replay, then restore. Confirm that Coffee on one route appears on that route alone. Confirm the wrong-key case shows missing input. Check that editing the recorder configuration or changing branch clears permission. Use a disposable checkout for fault tests. With SQLCipher append temporarily disabled the independent test suite must fail even when the six simulations pass. Inspect the recorded input, reply and read-back for every claim before accepting it.

## Limits of this pass

This is a review candidate. Evidence covers the named examples, calculator and configured journeys. File hashing currently scans the Git-visible tree. It does not attest external services, excluded inputs or an installed environment. The preliminary author comparison cannot establish identity. Source excerpt privacy, malformed third-party event handling, complex concurrency and traces spanning processes need more work. Keep exports local until inspected. Full repository governance and hardware trials are outside the recorded test run.
