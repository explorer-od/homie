# contracts/examples

Sample data that every folder tests against.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (first slice: five formats) |

The rules of [contracts](../SPEC.md) apply here too.

## Owns

- Valid and invalid samples for each format
- The 29 everyday uses as data

## Must never

- Use real names, voices, addresses or keys
- Be edited just to make a failing test pass

## Boundaries

- **May use:** [contracts/schemas](../schemas/SPEC.md)
- **Used by:** [tests](../../tests/SPEC.md), [tests/journeys](../../tests/journeys/SPEC.md), [tests/tricks](../../tests/tricks/SPEC.md), [tests/recovery](../../tests/recovery/SPEC.md), [tests/speech](../../tests/speech/SPEC.md), [tests/bench](../../tests/bench/SPEC.md)
- **What others see:** Files named valid-*.json and invalid-<reason>.json

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| EXA-1 | Each valid sample passes its schema and each invalid one fails for the reason in its name. | Run every sample and compare the reason |

## Testing

Run by the schema tests.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
