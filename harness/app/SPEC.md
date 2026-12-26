# harness/app

Joins the parts into one program.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Built (settings, runtime, HTTP/WebSocket server, `python -m harness.app` CLI) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Reading settings
- Connecting ports to adapters
- Passing verified identity, approved context and gate results between components. Route model access through the gate before invoking a provider. Pass the selected audience and scope to delivery
- Starting and stopping in order

## Must never

- Contain a rule or a decision
- Be imported by anything

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md), [harness/registry](../registry/SPEC.md), [harness/gate](../gate/SPEC.md), [harness/runner](../runner/SPEC.md), [harness/planner](../planner/SPEC.md), [harness/clock](../clock/SPEC.md), [harness/delivery](../delivery/SPEC.md), [harness/front_door](../front_door/SPEC.md), [harness/adapters](../adapters/SPEC.md)
- **Used by:** nothing
- **What others see:** The program itself.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| APP-1 | A wrong setting stops the start and names the setting. The first start marks the data folder with the main key before storing anything else, so a later start with another key is refused before it serves, issues a code or writes. A folder from an earlier version has no mark but may hold homes: before the mark is written, the key must open the file of a home the start names (`HOMIE_BOOTSTRAP_HOME` or `--issue-code`), and a folder holding homes none of which is named is refused until one is. A refused start leaves the folder exactly as it was. | Each setting missing, misspelt and out of range; a main key that does not open the data already stored, before and after the first pairing, and over folders of earlier versions (one home, two homes, the first erase list), comparing every file before and after |
| APP-2 | Stopping finishes or undoes what was running. | Stop in the middle of each journey |

## Testing

Start it for real in each setup.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
