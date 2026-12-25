# items/sdk

The test kit for people writing items: a pretend harness, and the calls an item may make.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [items](../SPEC.md) apply here too.

## Owns

- Asking for records, time, other abilities and allowed websites
- A pretend harness for item tests

## Must never

- Offer a way round the gate
- Import the harness

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md)
- **Used by:** [items](../SPEC.md), [items/skills](../skills/SPEC.md), [items/connections](../connections/SPEC.md), [items/ai](../ai/SPEC.md)
- **What others see:** ask, save, find, schedule, say

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| SDK-1 | The pretend harness refuses what the real one refuses. | Run the same cases against both |

## Testing

The same cases against the pretend and real harness.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
