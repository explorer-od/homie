---
id: 017
title: Prove new packages work on an existing Homie build
status: draft
owner_approved:
folders: [tests, tools, tellback, specs, docs, items]
contracts: none
risk: Critical
---
# 017 · Prove new packages work on an existing Homie build

## Why

A contributor connecting a podcast player should be able to show the owner exactly which parts changed and which permissions were exercised. Builds on 016 and the existing review and Tellback checks.

## What will be true afterwards

- **R1** Build Homie once at the reviewed base. Install an unseen package from a temporary directory after startup. Pin the build digest, reject changes to shared implementation files during the journey and show the changed package files. Verify the complete result through ordinary setup, request and removal.
- **R2** Use generated identifiers and temporary endpoints. Exercise a structured two-argument call, a clarification containing multiple numbers, a private approval, a sensor event and an unfamiliar output that accepts an existing format. Change names, addresses, languages and patch parts independently. Compare the actual calls with independent expected arguments.
- **R3** Enforce folder imports and ownership using existing boundary checks. Add a failing example for a core import of a provider package and a silent fallback to a demo endpoint. Require an explicit explanation for a new core primitive in review. Include a deliberate bug that makes the new journey fail.
- **R4** Select checks through test metadata and actual changed paths. Run the complete extension journeys when the registry, gate, routing, port or approval contract changes. Missing metadata, skipped execution, changed inputs or absent observations prevent a passing claim.
- **R5** Tellback shows the reviewed build, enabled capabilities, patch selection, permission decision, verified result, denied attempts and uninstall evidence. Mark simulated providers and physical stand-ins. Link to actual assertion results. Discard personal values and secrets before recording.
- **R6** Repeat after a restart and a permission revocation across two homes and two phones. Support removal of the last package and recovery after a malformed update. Check stored grants and pending effects before and after.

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

Approve the proposed checks on core changes and the scope of the offline examples.

## How we will know

Break the destination resolver to always choose the first connection. The two-home case must fail. Restore it and repeat on the same build with package order reversed. Confirm that missing tests and stale recordings are visible.
