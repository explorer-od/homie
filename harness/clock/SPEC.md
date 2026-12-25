# harness/clock

Timers, repeating jobs and things that happen by themselves.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Durable schedules and due occurrences for timers and reminders. Skills own wording and user choices
- Repeating jobs in the home’s own time zone
- Events such as “a whistle was heard”

## Must never

- Read the computer’s time directly
- Run an ability itself
- Answer the person

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md)
- **Used by:** [harness/app](../app/SPEC.md)
- **What others see:** set, cancel, due, heard

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| CLK-1 | A timer survives a restart and rings once. | Restart before, during and after it is due |
| CLK-2 | A reminder missed while switched off is mentioned once, marked late. | Skip time past it |
| CLK-3 | Tests never wait for real time. | Fail any test here that sleeps |

## When things go wrong

| If | Then |
|---|---|
| The computer’s clock jumps | Use the home’s time zone, ring late rather than twice |

## Testing

A pretend clock that tests move forward.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
