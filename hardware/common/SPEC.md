# hardware/common

Parts, screws, fits and drawings used by more than one device.

| | |
|---|---|
| Level | **Physical** |
| Proof needed | Measured evidence, signed by a named person |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

The rules of [hardware](../SPEC.md) apply here too.

## Owns

- Shared parts, print settings and the drawing template

## Must never

- Contain firmware or pin tables that disagree with patch/boards
- Hide an open problem

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** [hardware/bathroom](../bathroom/SPEC.md), [hardware/kitchen](../kitchen/SPEC.md), [hardware/fridge](../fridge/SPEC.md), [hardware/nightstand](../nightstand/SPEC.md)
- **What others see:** Exports and tables.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| HCO-1 | A change here lists every device it affects. | Compare with each parts list |

## Testing

File checks, then a person.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
