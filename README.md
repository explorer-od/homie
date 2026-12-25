# OpenHomie

A home assistant for your household. One harness holds all the intelligence. Patches around the house only listen, show and sense.

**State: early, developed in public.** No product feature or device is built. The first code, the repository's own checks, is arriving as pull requests.

**Do not build the hardware from these files yet.** No qualified person has checked the power, battery, moisture or magnet designs.

[Licensing](LICENSING.md) says which licence covers software, hardware and documents.

| Read this | To find out |
|---|---|
| [Project overview](docs/PROJECT-VIEW.md) | What changed, the proposed build order, one request and human decisions |
| [Open items](docs/OPEN-ITEMS.md) | What is undecided, unproven or missing |
| [How we work](docs/HOW-WE-WORK.md) | How a change goes from idea to release |
| [Constitution](CONSTITUTION.md) | The fifteen rules nothing may break |
| [AGENTS.md](AGENTS.md) | What every coding agent reads first |
| [Specs](specs/README.md) | What gets built, in order |
| [Vocabulary](docs/VOCABULARY.md) | Shared meanings and ambiguous terms |
| [Repository boundary](SPEC.md) | Where each responsibility belongs |
| [Technical stack](docs/HOW-WE-WORK.md#technical-stack) | Proposed defaults and optional tools |
| [Stack comparison](docs/TECH-STACK.md) | Alternatives, small trials and what is still open |
| [Decision framework](docs/HOW-WE-WORK.md#decision-framework) | How to compare options and reopen a choice |
| [Decisions](docs/decisions/README.md) | What was chosen, and why |

Each mapped folder has a `SPEC.md` with its purpose, limits, numbered rules and the test that proves each rule.

## First contribution

Start with [contribution paths](CONTRIBUTING.md), [governance](GOVERNANCE.md) and [security reporting](SECURITY.md). Publication, licensing and delegated ownership remain open decisions. [Foundation](specs/000-foundation/spec.md) describes how to prove the workflow before building features.

## Automatic status

Open docs/architecture/working-model.html in the parent workspace. Click a status to inspect its source. Run `python3 docs/architecture/build_working_model.py --watch` from the parent workspace for automatic local refresh. Stop with Ctrl-C. The watcher checks the Markdown records every two seconds and the open page checks the local revision about every four seconds. No account or network service is needed.

The last successful page remains usable if the watcher stops or a record is invalid. The status label shows the difference. Keep working-model.revision.js beside the HTML. See [which fields drive the view](specs/README.md).

## Offline handbook

From the parent Homie workspace run `python3 docs/architecture/build_working_model.py` to regenerate the offline viewer. Append `--check` to detect stale output. The renderer and template live in the parent workspace. These checks cover documentation only. The standalone design tree remains readable as Markdown.

Run `python3 docs/architecture/verify_working_model.py` from the same parent workspace to exercise decision and folder conflict cases in memory.
