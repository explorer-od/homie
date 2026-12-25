# tests/bench

Tests on real devices on a test bench.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [tests](../SPEC.md) apply here too.

## Owns

- Its test cases and their reports

## Must never

- Reach inside a folder

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [contracts/examples](../../contracts/examples/SPEC.md)
- **Used by:** nothing
- **What others see:** A report.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| BEN-1 | A result records the board, firmware and date. | Check the record |
| BEN-2 | A bench that is switched off reports “not run”, never “passed”. | Switch it off |

## Testing

Deliberate bugs must be caught.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
