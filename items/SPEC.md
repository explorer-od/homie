# items

Everything Homie can do. Each item can be added or removed without touching the harness.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 100% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

## Owns

- One subfolder for each item, with its item.json, phrases, code and tests

## Must never

- Import the harness, the app, the patch or another item’s code
- Reach a file, website or key directly
- Need a change to the core

## Boundaries

- **May use:** [contracts/generated](../contracts/generated/SPEC.md), [items/sdk](sdk/SPEC.md)
- **Used by:** nothing
- **What others see:** item.json

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| ITM-1 | An item works in a home that has no other items, unless it lists them. | Install each one alone |
| ITM-2 | Every ability has phrases in Marathi, Hindi and English. | Check each item file |
| ITM-3 | Every item says what it touches, and touches nothing else. | Run it with everything else blocked |

## When things go wrong

| If | Then |
|---|---|
| An item can’t be built this way | Stop. Write a spec for the core change. Never work around it |

## Testing

Its own tests, then the shared item tests, then a journey.

## Folders inside

| Folder | For | Level |
|---|---|---|
| [sdk](sdk/SPEC.md) | The small toolkit an item uses to ask the harness for things. | Core |
| [skills](skills/SPEC.md) | Everyday uses such as lists, chores, routines, timers and guides. | Standard |
| [connections](connections/SPEC.md) | MCP servers, other agents and channels such as Telegram. | Standard |
| [ai](ai/SPEC.md) | AI models, speech to text and voices. | Standard |
| [parts](parts/SPEC.md) | Descriptions of sensors and outputs, by what they give. | Standard |
| [packs](packs/SPEC.md) | Several items offered together, such as a bathroom pack. | Standard |

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
