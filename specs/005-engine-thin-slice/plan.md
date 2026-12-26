# Plan for 005 · The engine, end to end

**Spec:** [spec.md](spec.md), approved 26 December 2026
**Read first:** the SPEC.md of contracts, harness/ports, gate, runner, app, adapters, front_door

## Approach
Homie saves a job and calls the engine for one burst. The engine gets the goal, the steps so far and the abilities on
offer, and asks Homie to perform each one. Homie answers "done", "refused" or "waiting". On "waiting" the burst ends,
and a later burst is rebuilt from the job record, so the engine keeps nothing. ADK is one adapter behind the port.

Considered and not chosen: keeping ADK's own session to resume. It would store words outside Homie's encrypted files
and tie the job to one engine.

## Applicable decisions
[0017](../../docs/decisions/0017-engine.md), proposed and approved with this spec, with 0005, 0007, 0010, 0011, 0012.

## Boundaries
The job coordinator lives in harness/runner, which may already use records, registry and the gate. The boundary map
does not change. The engine and tool ports live in harness/ports. ADK and MCP each live in one adapter.

## Confirming a tool's facts (R5)
The owner confirms them by switching the item on, and T05 makes that step print each tool ability with its facts. The
trusted copy is the installed item: the registry switches a changed item off (REG-2), so a new version with another
receiver is not offered until it is switched on again, after a restart too. An ability with a fact missing is asked
about every time. Nothing is carried over from an earlier version.

## Acceptance of 0017
The owner approved trying this direction with spec 005. [0017](../../docs/decisions/0017-engine.md) stays proposed
until its evidence, a second engine and the restart proof, is in.

## Order
T01 formats, T02 ports, T03 gate, T04 runner, T05 app, T06 MCP, T07 ADK, T08 trial. One at a time.

## What could go wrong
A restart in the middle of a step: the job records the step before it runs, and a repeat uses the same receipt.
An engine update that acts by itself: a test lists every ability it can reach. Cost: hard limits before each burst.
