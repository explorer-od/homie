# 0006 · Skill programs run in a WebAssembly box

**State:** proposed · **Scope:** harness/runner, items/skills, items/sdk · **Decision owner:** project owner

*On 25 December 2026 [0012](0012-simple-extensions.md) was proposed in its place, to keep the first version simpler. Kept because the box worked and may return.*

## Collision check

Key: items.isolation. No accepted record overlaps. [0002](0002-go-core.md) says items can be in any language because each runs in its own process. This proposal narrows that: a skill program must compile to WebAssembly. It supports RUN-2 and RUN-4 in the [runner](../../harness/runner/SPEC.md).

## Need

People will add skills written by others or by agents. The [stack](../HOW-WE-WORK.md#technical-stack) already says that a process alone is insufficient isolation. A second use exists from the start: lists and chores are both programs.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| Separate process only | Can still open files and websites | Known behaviour of every operating system | Simple | Low |
| Separate process with system limits | Can meet them | Not tried. Limits differ on Mac, Windows and Linux | Three sets of rules to keep right | Medium |
| Container for each skill | Can meet them | Not tried | Too heavy to install and run at home | Medium |
| **WebAssembly box (wazero) in a separate process** | File, network, key and time limits held in a trial on Linux. The memory limit is not proved | [small trials](../TECH-STACK.md) | One Go package with one small dependency | Low. Skills are rebuilt as ordinary programs |

## Proposal

Compile skill programs to WebAssembly and run them with [wazero](https://wazero.io/docs/), inside a separate process. The harness hands the box only what the gate allowed. TypeScript and Go come first, because a sample skill in each one ran in the box. Skills made only of steps or a written guide need no box. Speech models and MCP servers that run on the home computer can't work this way, so each needs its own warning and yes.

The strongest objection is that authors get fewer languages and libraries. The small toolkit in items/sdk has to make up for that. Someone who needs another language can offer an MCP server, which runs outside the box and gets its own warning.

If accepted, add these rules to the folder contracts and the boundary map in the same change:

- Runner: a program that takes too much memory is stopped by the memory limit, not only by the clock.

## Evidence required before acceptance

Repeat the trial on Mac, Windows and Linux. Show that the memory limit stops a program before the clock does, that a skill can't reach another skill's data, and that a crash leaves records unchanged. An independent reviewer should try to break out.

## Exit and reconsideration

Before any skill is published, change the runner only. Afterwards, both ways can run side by side while skills are rebuilt. Reopen if useful skills can't be written this way, or if the box is broken and not repaired.
