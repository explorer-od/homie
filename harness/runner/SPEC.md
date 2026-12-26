# harness/runner

Runs one ability at a time in its own closed-off process.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (in-process built-in collection actions with single-use gate verification; runs only the ability registered now under the approved ID and refuses a changed plan before touching records; refuses a decision that names no item digest or one other than the item installed now, so a replacement reinstalled and switched on needs a new decision; one read of the item gives both the version checked against the decision and the ability that runs; a replayed add whose entry was undone is reported done with reason undone and its own receipt, while reason exists is kept for an entry that is really there; receipts are a short hash of home, patch and request that fits the answer's 64-character receipt; child-process/container isolation for extensions in a later slice) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Starting, limiting and stopping an ability
- Carrying out a send exactly once, or saying it isn’t sure

## Must never

- Run anything without a decision from the gate
- Give an item direct access to files, network or keys
- Repeat a send by itself

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md), [harness/registry](../registry/SPEC.md), [harness/gate](../gate/SPEC.md)
- **Used by:** [harness/app](../app/SPEC.md)
- **What others see:** run(decision, ability, input) → result

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| RUN-1 | Nothing runs without a fresh yes from the gate for that exact request. | Missing, old, edited and borrowed decisions |
| RUN-2 | An ability that crashes, hangs or floods changes nothing. | Three badly behaved test items |
| RUN-3 | A send that may already have gone out is reported, never repeated. | Cut the connection at each step of sending |
| RUN-4 | An item can reach only what it declared. | An item that tries files, network, keys and another item’s data |
| RUN-5 | An extension container can’t reach the server’s data, another container or an address the owner hasn’t approved. | A badly behaved extension that tries each one and uses all the memory |

## When things go wrong

| If | Then |
|---|---|
| An ability passes its time limit | Stop it, undo its changes, answer “that took too long” |

## Testing

Real child processes, not only fakes.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
