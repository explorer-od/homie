# harness/runner

Runs one ability at a time in its own closed-off process.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (saved jobs an engine works on through the gate, approvals that wait and survive a restart, undo of a whole job, tool calls through a port, limits on cost and time; in-process built-in collection actions with single-use gate verification; runs only the ability registered now under the approved ID and refuses a changed plan before touching records; refuses a decision that names no item digest or one other than the item installed now, so a replacement reinstalled and switched on needs a new decision; one read of the item gives both the version checked against the decision and the ability that runs; a replayed add whose entry was undone is reported done with reason undone and its own receipt, while reason exists is kept for an entry that is really there; receipts are a short hash of home, patch and request that fits the answer's 64-character receipt; child-process/container isolation for extensions in a later slice) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Starting, limiting and stopping an ability
- Carrying out a send exactly once, or saying it isn’t sure
- Saved jobs. The engine chooses; every step gets its own gate decision. A step is recorded before it runs, never repeated after an unclear result, and after a tool reply a change needs a yes (RUN-1, RUN-3)
- A waiting job asks a person with words the harness wrote. The answer is used once. No answer before it expires means no
- A finished job keeps receipts and outcomes, not the words said
- Limits on rounds, and on cost and engine time for each job and each home's day (RUN-2)

A resent request reports how it ended. A burst's share is saved on the job too. A change is noted before it runs, so "undo" finds one cut off by a crash. Outside changes always wait for a yes.

A run that fails on a port names the port's error, so that the log can say what broke.

A job tells the log each step it takes or does not take, and how each turn of the engine ended (`harness/runner/job_log.py`). A fact names its request by the receipt, never by the id the patch sent. An ability the home doesn't have is told without its name, since the engine may have made it out of what was said.

## Saved jobs

- A change sent before a restart is marked uncertain before anything else is asked or sent.
- The job's record is the truth about a waiting approval, so a crash never leaves one nobody can answer.
- An unanswered approval closes its job once it expires: no answer means no.
- The patch that asked can take back its newest open question. Its job closes as cancelled, no later yes counts, and the same message sent again cancels nothing else. A question someone claimed on a phone is theirs, not the room's.
- One job is worked on by one caller at a time. Each burst sets its share of the limits aside first.
- A tool call is never shown as undoable: Homie has no way to take one back.
- A burst is told what it may still spend, and stops before a turn that would go over.

## Must never

- Run anything without a decision from the gate
- Give an item direct access to files, network or keys
- Repeat a send by itself

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md), [harness/registry](../registry/SPEC.md), [harness/gate](../gate/SPEC.md)
- **Used by:** [harness/app](../app/SPEC.md)
- **What others see:** run(decision, ability, input) → result; Jobs: start, answer, cancel_waiting, pending, claim, deliverable_to, grants, stop_grant, undo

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
