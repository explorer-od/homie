# tests/journeys

The 29 everyday uses, from request to answer.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

The rules of [tests](../SPEC.md) apply here too.

## Owns

- Its test cases and their reports

## Must never

- Reach inside a folder

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [contracts/examples](../../contracts/examples/SPEC.md)
- **Used by:** nothing
- **What others see:** A report.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

The JOU-2 startup journey checks two independently named packages with and without a required working output (017 R2, R10).

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| JOU-1 | Each of the 29 uses has a journey for its stage: working, refused and undone where it applies. | Match with uses.example.json |
| JOU-2 | A journey uses the real harness with pretend outside services. | Look at the setup |

The four-proxy journey runs in [test_patch_environments.py](../standins/test_patch_environments.py). It starts the CLI with two synthetic homes and pairs over HTTP. The proxies simulate one talk gesture per WebSocket request. This checks transport, lists and working outputs, without claiming live microphones, personal login or a provider cart.

## Testing

Deliberate bugs must be caught.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
