# Plan for 000 · Foundation

**Spec:** specs/000-foundation/spec.md (approved on 25 December 2026, see [approval](approval.md))
**Read first:** [tools](../../tools/SPEC.md), [.github](../../.github/SPEC.md)

## Approach
One Python package in `tools/checks` holds every check. `./check` runs it and CI calls the same command. Each check gets a good and a bad sample, written and seen to fail before the check. A shell script per check was considered and dropped, because it is hard to test.

## Applicable decisions
No decision is accepted yet. The work follows the agreed direction in 0010 and 0011. Replacing either later changes only `tools/` and `.github/`.

## Files
| File | Create or change | Its one job |
|---|---|---|
| `check`, `pyproject.toml`, `uv.lock` | Create | One command and pinned tools |
| `tools/checks/*.py` | Create | One module for each family of checks |
| `tools/tests/*.py` | Create | Good and bad samples |
| `.github/workflows/*.yml`, `.github/CODEOWNERS` | Create | Run `./check`, name who reviews |

## Order
T01 to T06, one at a time, then T07. No parallel work.

## What could go wrong
A check can pass because it looked at nothing. So each one says what it examined, and a missing tool fails.
