# hardware/bathroom

The bathroom speaker.

| | |
|---|---|
| Name | Bathroom patch |
| Runs | [patch](../../patch/SPEC.md) |
| Without it | Somebody with wet hands would have to find a phone. |
| Level | **Physical** |
| Proof needed | Measured evidence, signed by a named person |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

The rules of [hardware](../SPEC.md) apply here too.

## Owns

- Source design, exports, parts list, wiring, build steps and test record

## Must never

- Contain firmware or pin tables that disagree with patch/boards
- Hide an open problem

## Boundaries

- **May use:** [hardware/common](../common/SPEC.md)
- **Used by:** nothing
- **What others see:** Exports and tables.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| HBA-1 | Power, cord and moisture stay marked “not checked” until a qualified person signs. | Look for the signed record |
| HBA-2 | Every opening’s drip path is shown in a drawing. | Compare the openings list with the drawing |

## Testing

File checks, then a person.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
