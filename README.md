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

## Try it on one computer

You need Docker and nothing else: no account, no key and, once the images are built, no internet. Four stand-ins play the patches, so you type what you would say.

```
tests/standins/local.sh
```

The first run builds the images and makes your main key at `~/.homie/master_key`. Keep a copy of it somewhere else, because the stored data can't be read without it. The server refuses a key file that others can read, a group included, so a cloud secret must be mounted for the server's user alone (mode 0400). Then type a patch, a language if it isn't English, and the words:

```
bathroom shampoo is over
kitchen mr साखर संपली
nightstand hi चाय खत्म हो गई
fridge show list
```

Press Ctrl-D to stop. The list is still there the next time you start. It lives in the Docker volume `homie_data`, not in a folder: the database can crash the server on folders that Docker Desktop shares from a Mac.

| To do this | Run |
|---|---|
| Use another port than 8080 | `LOCAL_PORT=9000 tests/standins/local.sh` |
| Run the checks in Docker | `tests/standins/local.sh check` |
| Compare with a base branch too | `tests/standins/local.sh check all --base origin/main` |
| Plant deliberate bugs, which is slow | `tests/standins/local.sh check deep` |
| Erase the list for good | `docker volume rm homie_data` |

## Try the engine (a trial)

The engine works out what to do when a request is not a known phrase. It uses an online AI, so **everything you type in the trial goes to Google**. Type invented words only. It runs in a trial home of its own, with its own data.

```sh
gcloud auth application-default login          # once: your own sign-in, no key
tests/standins/local.sh trial YOUR_PROJECT     # the Google project, with Vertex AI switched on
```

Then try:

1. `we're out of shampoo and soap`, then `show list`, then `undo`.
2. `what does shampoo cost at the shop?` The pretend phone shows exactly what would be sent. Type `yes` or `no`.
3. In another window run `tests/standins/local.sh trial-restart` while a question waits (passing the same `COMPOSE_PROJECT_NAME` and `LOCAL_FOLDER` if you used custom ones to start the trial), then type `waiting`.

The trial caps estimated spend at ₹200 a day and ₹1,000 in total using conservative pre-call token-rate estimates set above the published default-model price. These limits are local estimates, not Google's billing meter: check Google's bill for the real charge. If you set `TRIAL_MODEL` to a different model, you must also set `TRIAL_PRICE_IN` and `TRIAL_PRICE_OUT` before starting. The shop is pretend, runs with no internet and has no access to Homie's data.

## First contribution

Start with [contribution paths](CONTRIBUTING.md), [governance](GOVERNANCE.md) and [security reporting](SECURITY.md). Publication, licensing and delegated ownership remain open decisions. [Foundation](specs/000-foundation/spec.md) describes how to prove the workflow before building features.

## Automatic status

Open docs/architecture/working-model.html in the parent workspace. Click a status to inspect its source. Run `python3 docs/architecture/build_working_model.py --watch` from the parent workspace for automatic local refresh. Stop with Ctrl-C. The watcher checks the Markdown records every two seconds and the open page checks the local revision about every four seconds. No account or network service is needed.

The last successful page remains usable if the watcher stops or a record is invalid. The status label shows the difference. Keep working-model.revision.js beside the HTML. See [which fields drive the view](specs/README.md).

## Offline handbook

From the parent Homie workspace run `python3 docs/architecture/build_working_model.py` to regenerate the offline viewer. Append `--check` to detect stale output. The renderer and template live in the parent workspace. These checks cover documentation only. The standalone design tree remains readable as Markdown.

Run `python3 docs/architecture/verify_working_model.py` from the same parent workspace to exercise decision and folder conflict cases in memory.
