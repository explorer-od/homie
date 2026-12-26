# harness/planner

Works out which ability a request means.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Matching known phrases in Marathi, Hindi and English. Sentence punctuation and spaces at the end (. ! ? ？ । ॥) are ignored and never stored. Each item file holds its own wording variants
- Keeping question intent: a request whose closing punctuation holds a question mark (? or ？) never runs an ability. Where it would have matched, the planner asks instead (“Do you want me to do that? Say it as a statement to go ahead.”)
- Reading a regional language tag as its base language (en-IN as en, hi-IN as hi, mr-IN as mr), for phrases and replies alike
- Saying its own questions, “I can't do that yet” and the stop message in the request's language, from `replies.json`. English when that language has none
- Requesting model assistance through a port only after the harness supplies an authorized, scoped context. Return a clarification when authorization is absent
- Asking one short question when it isn’t clear

## Must never

- Run an ability
- Decide whether something is allowed
- Show the model a key, or anything the asker may not see

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/registry](../registry/SPEC.md)
- **Used by:** [harness/app](../app/SPEC.md)
- **What others see:** plan(request) → ability and input, a question, or “I can’t do that yet”

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| PLA-1 | A known phrase never needs the AI model. | Every phrase of every item with the model switched off |
| PLA-2 | Two equally good matches lead to a question, not a guess. | Pairs of items with the same phrase |
| PLA-3 | The model can only pick from abilities offered on that patch. | A model that invents an ability |
| PLA-4 | It stops after six rounds and says what it managed. | A model that never finishes |

## When things go wrong

| If | Then |
|---|---|
| The model is slow, down or over the daily limit | Known phrases still work, and Homie says what is missing |

## Testing

Recorded model answers in normal checks. The real model only in the nightly run.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
