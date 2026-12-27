# patch/setup

Works out what the patch is from its hardware and tells the harness.

| | |
|---|---|
| Name | Setup |
| Level | **Standard** |
| Proof needed | 90% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [patch](../SPEC.md) apply here too.

## Owns

- The list of working parts
- The hello message
- Showing the pairing code or light

## Must never

- Contain the soul file; the harness keeps it
- Offer an ability itself

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [patch/parts](../parts/SPEC.md), [patch/boards](../boards/SPEC.md), [patch/link](../link/SPEC.md)
- **Used by:** [patch/shell](../shell/SPEC.md)
- **What others see:** hello()

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| SET-1 | The hello message lists exactly the parts that passed their test. | Every combination of failed parts |
| SET-2 | Adding a known part needs no new setting. | Plug in a known part and compare the message |

## Testing

All part combinations on a computer.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
