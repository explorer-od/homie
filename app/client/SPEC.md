# app/client

Talks to the harness.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 95% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Built (in-memory pairing, WebSocket subprotocol auth, one-shot approvals, unknown-format please-update handling) |

The rules of [app](../SPEC.md) apply here too.

## Owns

- Sending, receiving and reconnecting

## Must never

- Contain screen code
- Try an approval again by itself

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [app/vault](../vault/SPEC.md)
- **Used by:** [app/screens](../screens/SPEC.md)
- **What others see:** ask, approve, listen

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| CLI-1 | An approval is sent once, even if the person taps twice. | Double tap and lost reply |
| CLI-2 | An unknown reply leads to “please update”, not a guess. | A newer message version |

## Testing

A pretend harness that follows the contracts.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
