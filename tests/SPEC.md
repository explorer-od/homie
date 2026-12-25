# tests

Tests that need more than one folder. Tests of a single folder live inside that folder.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Designed, not built |

## Owns

- Everyday journeys, tricks, recovery, speech and bench tests

## Must never

- Reach inside a folder; they use only the front door, the app or a patch
- Replace the harness with a pretend one
- Be made easier to get a change through

## Boundaries

- **May use:** [contracts/generated](../contracts/generated/SPEC.md), [contracts/examples](../contracts/examples/SPEC.md)
- **Used by:** nothing
- **What others see:** Nothing imports this folder.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| TST-1 | Every test names the rule or everyday use it proves. | Match test names with rule numbers and uses |
| TST-2 | A test that sometimes fails is treated as a bug. | Run new tests twenty times |
| TST-3 | No test uses real people’s data or a paid service in normal checks. | Block the network and scan the data |

## When things go wrong

| If | Then |
|---|---|
| A test sometimes fails | Critical folder: stop merging there until fixed. Elsewhere: set aside for at most seven days with a named owner |

## Testing

The tests are themselves tested by adding deliberate bugs.

## Folders inside

| Folder | For | Level |
|---|---|---|
| [journeys](journeys/SPEC.md) | The 29 everyday uses, from request to answer. | Core |
| [tricks](tricks/SPEC.md) | Attempts to get round the rules: other homes, private words, hidden orders and false approvals. | Core |
| [recovery](recovery/SPEC.md) | Power cuts, lost internet, full disks, old backups and updates that go wrong. | Core |
| [speech](speech/SPEC.md) | The Marathi, Hindi and English speech test. | Core |
| [bench](bench/SPEC.md) | Tests on real devices on a test bench. | Core |

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
