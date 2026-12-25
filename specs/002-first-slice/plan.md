# Plan for 002 · First working slice of the server

**Spec:** [spec.md](spec.md) (draft: no code until the owner approves it)
**Read first:** the SPEC.md of [harness](../../harness/SPEC.md), [contracts](../../contracts/SPEC.md) and [tests](../../tests/SPEC.md)

## Approach
Build a thin line through the server first, so it can be tried early: pair a stand-in, send words, get an answer.
Then fill in the list skill behind the same line. Stand-ins are small Python programs that use the real network
connection, so a real board later replaces one without changing the server. Building each folder completely before
joining them was considered and dropped, because nothing could be tried until the end.

## Applicable decisions
0005, 0007, 0010, 0011 and 0012, which approving the spec accepts. 0001 and 0003 describe what is already in use.

## Boundaries and vocabulary
| Effect | Owner |
|---|---|
| Message shapes | `contracts` |
| Which home is asking | `harness/front_door` |
| Stored lists, undo | `harness/records` |
| What may run | `harness/gate`, `harness/registry`, `harness/runner` |
| Which ability the words mean | `harness/planner` |
| Fitting the answer to the parts | `harness/delivery` |
| The words and steps of the list | `items/skills` |
| Pretend patches | `tests/standins` |

Every core part is generic (R11). Records keep entries in named collections and do not know what a shopping list
is. Phrases, wording and "don't add it twice" live in the item. A special case in the core is a reason to stop and
specify the general capability.

**Test setups.** Example homes, their settings and registry entries are written once in `contracts/examples` and
used by folder tests and journeys. Specific words and uses belong there and in items, never in the core (R11).
The journeys run as a table: home, patch, language and missing part. Two people in one home are added with the
first private item, which this slice does not have.

## Files
| File | Create or change | Its one job |
|---|---|---|
| `tools/checks/quality.py`, `tools/boundaries.json`, `docs/HOW-WE-WORK.md`, `pyproject.toml`, `uv.lock` | Change | Run and measure tests outside `tools`, require 100% of lines and branches, add the packages |
| `contracts/schemas/*.schema.json`, `contracts/generated/*.py`, `contracts/examples/*.json` | Create | The five formats and their samples |
| `harness/ports/*.py` | Create | Storage, clock and patch connection, each with a fake |
| `harness/adapters/*/` | Create | SQLite and WebSocket |
| `harness/{records,front_door,registry,gate,runner,planner,delivery,app}/*.py` | Create | One core part each |
| `items/skills/lists/` | Create | The list skill: item file and phrases |
| `tests/standins/*.py`, `tests/journeys/test_shampoo.py` | Create | Four stand-ins and the whole journey |
| `Dockerfile` | Create | The one container |

## Between the parts
The messages are the five contracts. Each core part's public calls are the "What others see" line of its SPEC.md.
T02 and T03 fix exact field and method names, and later tasks use them unchanged.

## Order
One task and one pull request at a time, in the order of [tasks.md](tasks.md). Each builds on the one before.
No parallel work. T01 goes alone: it changes the checks, and the check of the base revision can only use
packages that are already on `main`.

## What could go wrong
- The checks today run only the tests in `tools`. T01 has to fix that before any server code counts as tested.
- `sqlcipher3` may not install in the container or on a Mac. T04 finds out first and stops for a decision if so.
- Stand-ins can agree with the server and both be wrong about a board. Board timing, audio and scale stay unproven.
