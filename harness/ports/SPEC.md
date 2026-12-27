# harness/ports

The plugs. Each one says what the harness needs from the outside, without saying who provides it.

| | |
|---|---|
| Name | Store |
| Without it | The list would be gone after a power cut. |
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Built (storage, clock, patch link, engine, tools, log) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Interfaces for storage, clock, speech, voice, AI model, the engine that chooses abilities, tool servers, network, patches and notifications
- A fake for each port, used in tests
- The fixed list of what a log line may hold. A value that does not fit is written as `?`
- One shared test set for each port

## Must never

- Contain a working implementation other than the fake
- Import a vendor’s library

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md)
- **Used by:** [harness/records](../records/SPEC.md), [harness/registry](../registry/SPEC.md), [harness/gate](../gate/SPEC.md), [harness/runner](../runner/SPEC.md), [harness/planner](../planner/SPEC.md), [harness/clock](../clock/SPEC.md), [harness/delivery](../delivery/SPEC.md), [harness/front_door](../front_door/SPEC.md), [harness/adapters](../adapters/SPEC.md), [harness/app](../app/SPEC.md)
- **What others see:** Interfaces only.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| PRT-1 | Every port has a fake and a shared test set, and the fake passes it. | List ports and check both exist and pass |
| PRT-2 | Every call has a time limit and a named way to fail. | Check each port method takes a deadline and lists its errors |

## Testing

The shared test set runs against the fake here and against the real thing in adapters.

A new field of a log line fails `harness/ports/test_log_complete.py` until it says what it may hold, and so does a port error whose name the log can't take.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
