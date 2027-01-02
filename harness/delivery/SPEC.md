# harness/delivery

Fits the answer to the place: speech, screen, light, sound or the person’s phone.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (fits an answer to the screen, speaker, light and sound of a patch, persists context-aware clarifications across restart, and enforces private phone claim ownership) |

Pictures of Marathi and Hindi text are not built. See DEL-4 below.

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Choosing how to answer from what the patch has
- Short spoken wording and longer shown wording
- Reading a list aloud where there is no screen: its first three entries, then how many more, in the answer’s language
- Saying a long list is on the screen, in the answer’s language (English, Hindi or Marathi; a regional tag such as hi-IN uses its language; any other language gets English)
- Moving a private answer to the phone

## Must never

- Change what the answer says
- Send private words to a shared patch without explicit approval for that answer
- Know which model of patch it is; only what it can do

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md), [harness/registry](../registry/SPEC.md)
- **Used by:** [harness/app](../app/SPEC.md)
- **What others see:** deliver(answer, patch, authorizedAudience)

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

For a quantity correction, prefer a single measured field over bare numbers. Ask again when multiple candidate quantities remain (016 R5).

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| DEL-1 | No private word reaches a shared patch unless that one answer was shared. | Every private answer at every kind of patch, searching all output |
| DEL-2 | Every mix of parts gives a usable answer, including a patch with only a light. | All combinations of screen, speaker, light and sound |
| DEL-3 | Long lists are shown, not read out, when there is a screen. | A list of twelve on a patch with both |
| DEL-4 | Marathi and Hindi letters join correctly in every picture. | Compare a fixed list of phrases with HarfBuzz |

## When things go wrong

| If | Then |
|---|---|
| The patch has gone offline | Keep the answer for the phone. Never read an old answer aloud later |

## Testing

All combinations of patch parts.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
