# items/ai

AI models, speech to text and voices.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 100% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [items](../SPEC.md) apply here too.

## Owns

- One item for each model, speech service or voice
- The test score of each

## Must never

- Import another item’s code
- Touch anything item.json doesn’t list

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [items/sdk](../sdk/SPEC.md)
- **Used by:** nothing
- **What others see:** item.json

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| AIM-1 | A daily limit in rupees is always set and kept. | Reach the limit |
| AIM-2 | Private words go only to a model the person has allowed. | A private request with only an outside model |

## Testing

Its own tests and the shared item tests.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
