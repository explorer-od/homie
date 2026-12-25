---
id: 000
title: Foundation
status: approved
owner_approved: 2026-12-25
folders: [tools, .github, contracts, harness, patch, app, items, hardware, tests, specs, docs, check, pyproject.toml, uv.lock, .gitignore, AGENTS.md, README.md]
contracts: none
risk: Critical
---
# 000 · Foundation

## Why
Agents drift when rules are only written down. The checks have to exist before the first line of product code, so every line is made under them.

## What will be true afterwards
- **R1** `./check` runs the same reproducible local checks on a laptop and in CI. CI separately verifies host grants, review and revision.
- **R2** `./check fast` finishes within a minute, and `./check` within ten, on a documented reference laptop with pinned versions and cache state, excluding nightly and remote checks.
- **R3** Each check in [How we work](../../docs/HOW-WE-WORK.md#checks) catches its own deliberately bad sample.
- **R4** A required check that didn't run counts as failed.
- **R5** Nobody, including the owner and any bot, can change `main` except through a pull request with `all-checks` passed.
- **R6** Agents use separate scoped automation identities, without permission to change repo settings.
- **R7** The nightly run compares GitHub's real settings with the written ones and raises an issue if they differ.
- **R8** A practice change goes from spec to release and back to the earlier version.
- **R9** The trusted gate rejects stale review, changed integration revisions and incomplete required results. Test a fork and a queue event.
- **R10** Serial assignments must survive restart and cancellation. Parallel writes remain disabled until the [failure drills](../../docs/HOW-WE-WORK.md#failure-drills) pass.
- **R11** Changing policy requires the protected baseline, independent review and owner approval. A modified checker cannot certify itself.
- **R12** Verify authorization for the exact digest before signing. Refuse a substituted artifact and rehearse a failed upgrade.

## Examples
| Given | When | Then |
|---|---|---|
| A pull request where the gate imports the planner | It is opened | Refused by the boundary check, naming both folders, rule 11 and the way to fix it |
| A pull request whose new test also passes on the empty stub | It is opened | Refused by the test-first check |
| A pull request that marks one test as skipped | It is opened | Refused by the weakened-test check |
| A check whose tool is missing | `./check` runs | The result is failed, not passed |
| An agent tries to push straight to `main` | It pushes | GitHub refuses |

## Not included
Any Homie feature. Any real AI, speech or home data. The device test bench, which comes with the first real board.

## Privacy and safety
The repo stays private at first. Only the release step can use a signing key, and it waits for the owner.

## Questions for the owner
These are listed in [How we work](../../docs/HOW-WE-WORK.md#decisions). They must be answered before approval.

## How we'll know
An independent reviewer using a different tool runs the fixtures below. The integrator records each command, tested revision, expected and actual result, elapsed time and missing evidence in `notes.md`. These are acceptance cases for planning after approval.

| Rules | Exercise | Required observation |
|---|---|---|
| R1, R2 | Run the same clean checkout locally and in CI on recorded reference machines | Same decisions, both time limits measured |
| R3, R4 | Pair every good sample with a broken one, then remove a tool | Correct rule identified. Missing evidence blocks |
| R5, R6, R7 | Try direct writes with each role, simulate settings drift in a test repository | Denials recorded, issue raised and merging suspended until verified |
| R8, R12 | Upgrade synthetic data, substitute a digest, interrupt rollout, restore | Wrong digest refused, previous version usable and receipts intact |
| R9, R11 | Submit a fork that edits its checker, then advance the base and replay an old success | No privileged job for the fork. Old result rejected. Trusted baseline still applies |
| R10 | Stop and restart a serial assignment. Exercise competing claims before enabling parallel mode | Single current holder, no duplicated effects, stale generation refused |
