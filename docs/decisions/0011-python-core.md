# 0011 · Python for the server, TypeScript for the app, C for the patches

**State:** proposed · **Scope:** harness, app, patch, contracts/generated, tools · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

## Collision check

Keys: harness.language, app.language, patch.language. It would replace [0002](0002-go-core.md), which chose Go. TypeScript and C stay the same. It relies on [0010](0010-container-first.md), because Docker makes every language equally easy to install.

## Need

On 25 December 2026 the owner asked for a stack that is simple, approachable for open-source contributors, lasting, and rich in available tools. The owner knows Python and wants to learn Go and Rust. Agents will write most of the code.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| **Python** | Meets them, with strict type checks required | Storage, live connections, type checks and planted bugs in the [small trials](../TECH-STACK.md) | Regular updates of Python and its packages | Medium |
| Go | Meets them | Storage and planted bugs were tried. [Agent tools exist](https://github.com/google/adk-go) | Fewest updates. Speech work would still need Python | Medium |
| TypeScript | Meets them | Not tried for the server | Many small packages | Medium |
| Rust | Meets them | Not tried | Slower to write and review | Medium |

## Proposal

Use Python for the server, the checks and the everyday journeys. Agents make writing code cheap in any language. They don't make up for tools that don't exist, for people who can contribute, or for the owner's own judgement when approving permission and storage code. Python is strongest on all three.

These keep Python safe over the long term:

- Strict type checks and fixed package versions, from the first line.
- Few direct packages, each behind a port.
- Formats and journey tests that don't depend on the language, so any part can be rewritten in Go or Rust behind the same tests.
- No agent framework in the core. Google ADK or another can power an extension. The gate always decides what is allowed.

The strongest objection is that Go catches more mistakes before running and needs less upkeep over the years. The rules above narrow that gap but don't close it.

Changed in the draft folder contracts on 25 December 2026: contracts and contracts/generated say Python in place of Go, and the shared formats are written once as Python types that produce the JSON Schema.

## Evidence required before acceptance

Build the first journey, "shampoo is over", with strict types and all checks. Repeat the storage and connection trials inside the container on a rented server. Have one person who has never seen the project add a small extension, and record where they get stuck.

## Exit and reconsideration

Rewrite one part at a time behind its port and tests. Reopen if type checks and tests keep missing mistakes that Go would catch, or if a measured limit can't be met.
