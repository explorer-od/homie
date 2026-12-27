# Tellback

Tellback replays selected tests from a local Git checkout. Each route shows the request, the observed calls, the test outcome and any subsequent observations. The project supplies the vocabulary. Test descriptions express intent. The page identifies their source and flags edits relative to HEAD. Human approval requires separate evidence.

## Run

Use the project's existing environment with the toolkit and pytest available.

```sh
uv run python -m tellback open
uv run python -m tellback check
uv run python -m tellback export ../report.html --verify
```

Use `--project PATH` to read a different checkout. **Run it** allows its tests to execute locally, including automatic reruns. Only use repositories and commands you trust. Editing any Git-visible input marks the last recording stale on detection. After one quiet poll the live server replays all labelled tests. Changes to the branch, commit or recorder configuration require a new Run it. An edit during execution discards that batch. Ignored files, services, dependency installations, symlink targets and environment variables are outside the fingerprint.

**Run scenario and independent tests** adds the slower checks specified by the project. The equivalent CLI flag is `--verify` for check and export. The ordinary automatic rerun leaves independent results pending for a changed snapshot. A diagnostic export can be written even when the command fails. Check the exit status. Empty discovery and failed tests fail verification.

## Metadata

The default Python adapter discovers top-level pytest functions in test modules. Put Scenario, Who, Where, Starts and Wish on separate lines of a module docstring. In each test docstring, put a short title and optionally Kind and Ends. A placeholder such as `{total}` refers to a field observed at runtime. Unseen inputs stay missing. Explicit metadata can also describe tests without embedding labels in source.

| Source | Purpose |
|---|---|
| Git file list, names, folders, SPEC.md and README.md | Parts, responsibilities and rule references |
| JSON Schema title, $id and properties | Contract names, formats and fields |
| .tellback/areas.toml and icons.toml | Optional grouping and drawings |
| .tellback/types.toml | Display names, effects, outcome rules, permitted strings, required route kinds, independent checks |
| .tellback/languages.toml | File extensions, metadata adapter and recorder command |
| .tellback/scenarios.toml | Alternative scenario and test metadata, with precedence over docstrings |
| .tellback/look.toml | Optional visual overrides |

### Add a recorder

For a language without syntax support, set the adapter to metadata and point record at a real test runner that emits events. Here is a minimal configuration.

```toml
# .tellback/languages.toml
[javascript]
adapter = "metadata"
files = [".cjs"]
record = "node test.cjs {tests}"
```

```toml
# .tellback/scenarios.toml
[[scenario]]
file = "test.cjs"
scenario = "sum"
title = "Add numbers"
who = "caller"
where = "."
starts = "Add {a} and {b}"
wish = "find the sum"

[[scenario.tests]]
name = "sum"
title = "Adding two numbers"
kind = "works"
ends = "The total is {total}"
```

The command receives selected IDs such as `test.cjs::sum` as separate arguments. Emit JSON lines prefixed by `::tellback:: `. Optional started and at events report progress. Each test must emit a done object with test ID, elapsed seconds in took, result, why and calls. Each call supplies n, parent, file, fn, line, at, took, args, result or raised, ran, saw, was, now, log and gaps. Use checkout-relative source paths and report unobserved work in gaps. The executable Node example in test_review.py runs the function, checks its answer and demonstrates that changing the implementation changes the outcome. A new syntax adapter can be registered in reader.ADAPTERS for richer source analysis. Independent test runners register in evidence.RUNNERS.

### Evidence limits

Python records the test body. Setup, dependencies and process boundaries can hide work. Grouping and branch explanations are inferred. The Python recorder limits displayed strings using capture.strings and capture.errors. It masks common credential fields and omits raw log messages. Custom recorders must filter their own output. Exports also contain project text and source excerpts. Use synthetic data and inspect exports before sharing.
