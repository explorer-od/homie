# items/packs

Several items offered together, such as a bathroom pack.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 100% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [items](../SPEC.md) apply here too.

## Owns

- The list of items and exact versions

## Must never

- Import another item’s code
- Touch anything item.json doesn’t list

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md)
- **Used by:** nothing
- **What others see:** item.json

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| PCK-1 | A pack asks for exactly what its items ask for, shown one by one. | Compare the lists |
| PCK-2 | Removing a pack keeps data and items used by others. | Two packs that share an item |

## Testing

Its own tests and the shared item tests.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
