# patch/link

The protected connection to the harness, including pairing and updates.

| | |
|---|---|
| Name | Connection |
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

The rules of [patch](../SPEC.md) apply here too.

## Owns

- Pairing and the patch’s own key
- Reconnecting
- Checking and installing firmware updates

## Must never

- Accept a harness it wasn’t paired with
- Install an unsigned update
- Hold any person’s key

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [patch/boards](../boards/SPEC.md)
- **Used by:** [patch/setup](../setup/SPEC.md), [patch/shell](../shell/SPEC.md)
- **What others see:** connect, send, receive, update

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| LNK-1 | Only the paired harness is accepted. | A copy with the same name and address |
| LNK-2 | A bad update goes back to the old version by itself. | Cut the power at each step; send a damaged and an older file |
| LNK-3 | Reconnecting slows down instead of flooding. | Refuse a thousand connections |

## When things go wrong

| If | Then |
|---|---|
| The key is lost or damaged | Go back to pairing. Never connect without it |

## Testing

Attacks on a computer; power cuts on the bench.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
