# patch/shell

What the person feels at the patch: hold to talk, lights, sounds, and what works offline.

| | |
|---|---|
| Name | Hold and talk |
| Level | **Standard** |
| Proof needed | 90% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [patch](../SPEC.md) apply here too.

## Owns

- The talk control
- Lights and sounds for hearing, thinking, done and problem
- Clock, volume, mute and running timers without the harness

## Must never

- Decide what a request means
- Show something private it wasn’t sent

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [patch/parts](../parts/SPEC.md), [patch/link](../link/SPEC.md), [patch/setup](../setup/SPEC.md)
- **Used by:** nothing
- **What others see:** The top of the firmware.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| SHL-1 | Every press gives a sign within a tenth of a second. | Time each control |
| SHL-2 | Mute works with no harness and after a restart. | Both cases |
| SHL-3 | The patch never looks as if it is listening when it isn’t, or the other way round. | Every state, including errors |

## Testing

Every state and change of state on a computer.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
