# patch/parts

Talks to each microphone, screen, speaker, scale, button and light.

| | |
|---|---|
| Name | Mic, light and speaker |
| Level | **Standard** |
| Proof needed | 90% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [patch](../SPEC.md) apply here too.

## Owns

- One driver for each part
- A self-test for each part

## Must never

- Know which device it is in
- Import another driver
- Send anything to the harness

## Boundaries

- **May use:** [patch/boards](../boards/SPEC.md)
- **Used by:** [patch/setup](../setup/SPEC.md), [patch/shell](../shell/SPEC.md)
- **What others see:** start, test, read or show

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| DRV-1 | A part that fails its self-test is reported as missing, not as working. | Unplugged, stuck and noisy readings |
| DRV-2 | A driver never blocks the others. | A part that stops answering |

## When things go wrong

| If | Then |
|---|---|
| A reading is impossible | Drop it and count it |

## Testing

Pretend parts on a computer, real parts on the bench.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
