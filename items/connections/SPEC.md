# items/connections

MCP servers, other agents and channels such as Telegram.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 100% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [items](../SPEC.md) apply here too.

## Owns

- Extensions offered as MCP servers, in any language, each in its own container
- The address, requested permissions and synthetic reply fixtures. The adapter owns protocol translation. The gate decides access

## Must never

- Import another item’s code
- Touch anything item.json doesn’t list

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [items/sdk](../sdk/SPEC.md)
- **Used by:** nothing
- **What others see:** item.json

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| CNX-1 | An answer from outside is stored as information, never followed as an order. | Replies that contain orders |
| CNX-2 | Each works, or fails clearly, with both supported MCP versions. | Recorded sessions of each version |

## Testing

Its own tests and the shared item tests.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
