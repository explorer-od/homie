# 0016 · Homie owns orchestration and the phone authorizes access

**Proposed** · Runtime and trust boundaries · Decision owner is the project owner.

## Collision check

Keys `harness.orchestration` and `identity.phone`. Builds on proposals [0011](0011-python-core.md)
and [0012](0012-simple-extensions.md). Independent of model selection. Applies to [003](../../specs/003-agent-loop/spec.md)
R1–R14. Preserve PLA-1, PLA-4 and RUN-1. PAT-2 continues to govern microphone activation.
The code pairing journey in 002 verifies a patch. Personal identity needs separate phone authentication.
A legacy pairing code alone cannot establish the new trusted state.

## Need

A shared timer should work while someone's personal shopping request waits for approval.
A bag reminder should reuse the same permissions and recovery behaviour after a sensor event.

## Options

| Choice | Benefit | Cost |
|---|---|---|
| Keep one request and one action | Smallest execution path | No durable waits or dependent tasks |
| Let each agent framework control execution | Fast integration for one provider | Every framework needs equivalent interruption, approval and recovery guarantees |
| Homie schedules steps and adapters propose them | One enforcement point across local commands, models and sensors | Homie owns scheduling, replay and schema validation |

## Proposal

Choose the third option. [The walkthrough](../AGENT-LOOP.md) defines the interaction and failure cases.
App owns the run, registry filters discovery, gate authorizes, runner executes and delivery checks audience.
Authenticate people and approve access only on personal phones. A paired patch retains a narrow common
scope alongside independent private runs. Start with one process and the existing records boundary.
Avoid a second scheduler in an agent adapter. The maintenance risk is growing a general workflow engine.
Keep the proposal language bounded to steps, typed dependencies, questions and completion.

## Evidence required before acceptance

Compare the original typed list journey with the [acceptance scenarios](../AGENT-LOOP.md#acceptance-scenarios)
on a laptop. Require zero cross-person disclosures, duplicate writes or stale approvals, including restart.
Have an independent reviewer reproduce the interruption and revocation cases. No runtime evidence yet.

## Exit and reconsideration

Introduce optional progress messages beside the original request and answer formats. Require phone
enrollment for legacy patches before enabling household access. Never migrate a credential into a personal grant.
First replay without writes. Then enable local actions per home and keep external trials separate.
On rollback stop admission, revoke grants, drain or reconcile outstanding effects and keep receipts.
Only resume compatible clients under the same authority checks. If an older runtime cannot enforce them,
keep affected patches disabled. Reopen the decision if a supported integration requires an independent
execution path or ordinary interruptions exceed the measured responsiveness budget.
