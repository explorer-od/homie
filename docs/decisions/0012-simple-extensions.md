# 0012 · Three ways to extend Homie: steps, a guide or an MCP server

**State:** proposed · **Scope:** items, harness/runner, harness/registry · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

## Collision check

Key: items.isolation. It would replace [0006](0006-skill-box.md), which ran skill programs in a WebAssembly box. It keeps every rule in the [gate](../../harness/gate/SPEC.md), including GATE-5: outside text can't trigger a change without a person's yes.

## Need

Contributors should need to learn as little as possible. The box worked in a trial, but it adds a build step and a toolkit that exist only in this project.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| WebAssembly box with its own toolkit | Meets them. Strongest limits | [Small trials](../TECH-STACK.md) | A toolkit to build, document and maintain | Low |
| Plug-ins loaded inside the server | Fails. A plug-in could read everything | Known behaviour of Python | Lowest | High |
| **Steps, a written guide, or an MCP server in its own container** | Meets them if containers are limited as below | [MCP](https://modelcontextprotocol.io/docs/sdk.md) has official libraries in many languages. The container limits aren't tried yet | An open standard that others maintain | Low |

## Proposal

1. **Steps.** A file that joins existing abilities. No code.
2. **A written guide.** Plain writing that the AI model follows.
3. **An MCP server.** Any language, in its own container.

Built-in uses such as lists, chores and timers are ordinary Python folders in this repo, reviewed like the rest.

An extension container has no access to the server's data, keys or other containers. It reaches the internet only at addresses the owner approved. The owner adds it on the server. Homie never controls Docker, so it can't install one from a message. Every tool starts as "ask me each time".

The strongest objection is that adding a program takes a step on the server, not a tap on the phone. Bring the box back if people want one-tap installs.

Changed in the draft folder contracts on 25 December 2026: items/sdk is a test kit with a pretend harness, items/connections covers MCP servers, and the runner has a rule about what an extension container can reach.

## Evidence required before acceptance

Show that a badly behaved extension container can't reach the server's data, another container or an unapproved address, and can't use all the memory. Have a newcomer publish one from the guide alone.

## Exit and reconsideration

The box can be added beside these three without changing them. Reopen when more than a few people ask for one-tap installs.
