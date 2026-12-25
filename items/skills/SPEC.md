# items/skills

Everyday uses such as lists, chores, routines, timers and guides.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 100% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [items](../SPEC.md) apply here too.

## Owns

- Skills written as steps, as a guide, or as an ordinary Python folder reviewed in this repo
- User intent, wording and workflow choices. Use the SDK for scheduling and undo. The harness owns durable state and permission checks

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
| SKL-1 | A skill written as steps can only join abilities that already exist. | A step that names an unknown ability |
| SKL-2 | Each skill has at least one everyday use in tests/journeys. | Match skills with journeys |

## Testing

Its own tests and the shared item tests.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
