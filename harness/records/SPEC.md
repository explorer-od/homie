# harness/records

Stores everything and keeps homes and people apart.

| | |
|---|---|
| Name | Records |
| Without it | A mistake in one place could mix up the data of two homes. |
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (read, change, undo, erase; export and restore in a later slice) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Storage of authorized harness-side item data. The personal phone vault owns device-local private material
- Separation of homes and private spaces
- Undo, erase, backup and restore
- The log of what happened, without private words

## Must never

- Decide who may see something
- Accept a home or person taken from the request itself
- Write private content to a log

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md)
- **Used by:** [harness/registry](../registry/SPEC.md), [harness/gate](../gate/SPEC.md), [harness/runner](../runner/SPEC.md), [harness/clock](../clock/SPEC.md), [harness/delivery](../delivery/SPEC.md), [harness/front_door](../front_door/SPEC.md), [harness/app](../app/SPEC.md)
- **What others see:** read, change, undo, erase, export, restore

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| REC-1 | One home can never read, change, count or detect another home’s records. | Two homes with the same names and ids; try every operation across them |
| REC-2 | A change is saved whole or not at all. | Stop the process at every write step, restart, compare |
| REC-3 | Undo restores exactly what was there, and refuses if someone has changed it since. | Random sequences of change and undo |
| REC-4 | Erased data does not come back from a backup. | Erase, restore an older backup, look for it |
| REC-5 | Logs contain no private words. | Plant a marker word in private data and search every log |
| REC-6 | Every home and person file has its own key, and no key is stored beside the files. | Open each file with another file’s key; search the data folder and backups for keys |

## When things go wrong

| If | Then |
|---|---|
| The disk is full | Refuse the change, say so, keep reading |
| The file is damaged | Stop writing and offer the last good backup |
| Two writers, in one process or in two, each change one setting from the value they read | Only the first writes over that value (`put_kv_if`); the other is told no, changes nothing and reads again. No value is not the same as an empty one |

## Testing

Runs on real SQLite files as well as the fake. Random-order tests for undo.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
