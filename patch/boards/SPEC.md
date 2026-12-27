# patch/boards

Which pin goes where, one file for each device.

| | |
|---|---|
| Name | Boards |
| Level | **Physical** |
| Proof needed | Measured evidence, signed by a named person |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

The rules of [patch](../SPEC.md) apply here too.

## Owns

- Pin numbers, screen size and battery details for each device

## Must never

- Contain logic

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** [patch/parts](../parts/SPEC.md), [patch/link](../link/SPEC.md), [patch/setup](../setup/SPEC.md)
- **What others see:** One table for each device.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| BRD-1 | No pin is used twice, and none is one the chip reserves. | Check every board file against the chip’s pin list |
| BRD-2 | Each board file matches the wiring in hardware/. | Compare the two tables |

## Testing

File checks, then continuity on the real board by a person.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
