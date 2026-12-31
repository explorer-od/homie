---
id: 017
title: Prove new packages work on an existing Homie build
status: approved
owner_approved: 2026-12-31
folders: [tests, tools, tellback, specs, docs, items]
contracts: none
risk: Critical
---
# 017 · Prove new packages work on an existing Homie build

## Why

A contributor connecting a podcast player should be able to show the owner exactly which parts changed and which permissions were exercised. Builds on 016 and the existing review and Tellback checks.

## What will be true afterwards

- **R1** Build each reviewed revision once. Use the candidate build for the acceptance run and the base build for comparison. Install an unseen package from a temporary directory after startup. Pin the build digest, reject changes to shared implementation files during the journey and show the changed package files. Verify the complete result through ordinary setup, request and removal.
- **R2** Use generated identifiers and temporary endpoints. Exercise a structured two-argument call, a clarification containing multiple numbers, a private approval, a sensor event and an unfamiliar output that accepts an existing format. Change names, addresses, languages and patch parts independently. Compare the actual calls with independent expected arguments.
- **R3** Enforce folder imports and ownership using existing boundary checks. Add a failing example for a core import of a provider package and a silent fallback to a demo endpoint. Require an explicit explanation for a new core primitive in review. Include a deliberate bug that makes the new journey fail.
- **R4** Select checks through test metadata and actual changed paths. Run the complete extension journeys when the registry, gate, routing, port or approval contract changes. Missing metadata, skipped execution, changed inputs or absent observations prevent a passing claim.
- **R5** Tellback shows the reviewed build, enabled capabilities, patch selection, permission decision, verified result, denied attempts and uninstall evidence. Mark simulated providers and physical stand-ins. Link to actual assertion results. Discard personal values and secrets before recording.
- **R6** Repeat after a restart and a permission revocation across two homes and two phones. Support removal of the last package and recovery after a malformed update. Check stored grants and pending effects before and after.

## Release criteria

- **R7** Classify changes by the actual diff and the dependency graph. An extension using existing interfaces passes only if it runs on the unmodified supported host build with zero edits to shared runtime, phone renderer, trust configuration or framework prompts. A platform change runs all reference packages on one candidate build. Record the server and phone asset digests before and after every installation. An adapter change requires its port contract tests. Mixed or unclassified changes take the broader checks.
- **R8** Build the test package after freezing the server and phone assets. Generate an unfamiliar domain, identifiers, nested arguments, units, optional parts and translated labels from a recorded seed. Derive expectations from the test fixture independently of the registry, planner, renderer and provider responses. Run a stable seed per PR and rotate an additional seed nightly. Print a replay command for each failure. A failure on either seed blocks a passing claim until the same case succeeds.
- **R9** Verify behaviour through ordinary phone setup and paired patch messages. Use an independent local service to count outbound calls, capture synthetic arguments and verify destination and readback. Compare what the person saw, what was approved and what executed. Direct fixtures that pre-authorize a binding or inject a plan prove only their isolated layer. A scripted model proves orchestration only. Label separately any evidence of language understanding from a real provider.
- **R10** Compare the same logical scenario across changes. Rename rooms, tool IDs, accounts, brands and endpoint hosts. Reverse package registration, translate labels and vary available outputs. Equivalent configurations produce equivalent authorized effects after mapping the generated IDs. Changing one permission, schema or part affects only dependent work. Run at least one control that changes the expected effect so a constant answer fails.
- **R11** Run controlled mutations in disposable copies whenever the corresponding boundary changes. First establish a green control, then require the intended assertion to fail on each broken copy. A startup error, unrelated failure or timeout cannot count as detecting the defect. Restore and rerun the control. Publish survived changes as missing coverage.
- **R12** A required scenario is green only when a fresh run includes the named assertions and their expected observations. Bind evidence to revision, base, build, configuration, grants, package digests, test IDs, seed, runner and relevant environment. Changing any input invalidates the affected evidence. Mark an incomplete dependency graph stale in full. Workers cannot publish older results over newer runs. Compare collected and executed cases. Count missing, skipped, expected failures, retries, cancellations and unavailable infrastructure separately. An incomplete baseline prevents a claim of improvement.

## Minimum acceptance matrix

Each row is a required scenario group. Test metadata links individual assertions to [016](../016-portable-capabilities/spec.md) and records the setup, action, expected state and external call count. The last column names a deliberate change the tests have to catch.

| Group | 016 rules | Run and expected observation | Deliberate break |
|---|---|---|---|
| Installation | R1, R10–R14 | Onboard an unseen package on a clean host. Reject cycles, duplicate IDs and incompatible upgrades. Recover the last valid revision after interrupted publication | Activate before validation |
| Provider choice | R3, R4, R11 | Two accounts expose identical tool names. Reverse discovery. Call only the authorized selection. With no valid default ask first | Always use the first account |
| Typed requests | R4–R6 | Correct the second of two quantities while preserving a date, nested array and boolean. Verify exact approved arguments and one write | Replace the first number |
| Patch change | R2, R16 | Disconnect a speaker, replay a stale announcement and restore it. Verify eligible offers and exactly one delivery within the authorized audience | Accept older announcements |
| Privacy | R3, R7, R17 | Switch member, expire the session and attempt a skill or personality privilege change. Observe zero private disclosures and zero new grants | Reuse a prior member's context |
| Concurrent work | R8, R18 | Delay a provider, submit unrelated work and repeat an event across restart. Observe one dispatch, one reservation and an independently completed job | Dispatch again on duplicate ID |
| Recovery | R6, R15, R18 | Lose acknowledgement after a write. Disable the package. Reconcile at the original destination with zero additional writes | Retry the uncertain write |
| Compatibility | R10, R12, R19 | Mix legacy and current items, remove one and restart. Keep the other usable and preserve unknown optional fields | Drop an unfamiliar field |
| Evidence | R9 | Remove an assertion, skip a case and complete an old run late. Tellback identifies the precise gap and refuses a green result | Count collection as execution |

## Review and enforcement

- **R13** Enforce existing folder boundaries and approved dependency directions in the repository checks. Inspect changed dispatch paths for decisions based on literal domain names, prompt fragments, provider URLs, account IDs or room labels. Flag suspicious matches with file and line for review. Require behavioural proof for approval. Treat test fixtures, translations and examples according to their declared role. A keyword scan alone cannot certify portability.
- **R14** A shared extension interface change includes a decision record with the invariant, two unrelated consumers, migration, owner, rollback and the test that fails if a special case returns. A temporary compatibility exception names exact files, reason, owner, expiry and removal test. Expired or widened exceptions fail. Authorization, home isolation and forbidden effects admit no waiver.
- **R15** Tellback starts with the complete repository map, affected boundaries, tested revision, pass and gap counts, and any owner decision. Drill down to changed contracts and consumers, added, modified or removed tests and their actual outcomes, the patch journey and the evidence for each rule. Show expected and observed results side by side. Use sanitized references to original records to avoid a second source of truth.

## Examples

| Given | When | Then |
|---|---|---|
| A new player on an authorized speaker | Request a podcast | The requested episode reaches that speaker |
| A sensor visible only in home A | Home B asks for the reading | No private reading or provider call |
| A service changes its input schema | Reconnect | The affected operation pauses for review |
| A test is removed or skipped | Open the PR comparison | Evidence is visibly missing |

## Privacy and safety

Use throwaway homes, recorded replies and isolated local services. Store only synthetic identifiers and decisions in public reports. Deny outbound traffic during fixture replay.

## Not included

A new test framework or paid live service in CI.

## Questions for the owner

The proposed checks use isolated synthetic services and existing CI. No additional product decisions are pending.

## How we will know

Break the destination resolver to always choose the first connection. The two-home case must fail. Restore it and repeat on the same build with package order reversed. Confirm that missing tests and stale recordings are visible.
