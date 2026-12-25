# app/vault

Keeps the phone’s key and private things on the phone.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

The rules of [app](../SPEC.md) apply here too.

## Owns

- The person’s key and PIN check
- Private storage when the harness is in the cloud

## Must never

- Send the PIN or key anywhere
- Write private words to a log

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md)
- **Used by:** [app/screens](../screens/SPEC.md), [app/client](../client/SPEC.md)
- **What others see:** unlock, store, read, erase

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| VLT-1 | The key can’t be read without the person unlocking it. | Read the storage directly |
| VLT-2 | Signing out leaves nothing readable. | Sign out and search |

## When things go wrong

| If | Then |
|---|---|
| The phone clears the storage | Explain, and use the recovery code |

## Testing

On real phone browsers as well as a computer.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
