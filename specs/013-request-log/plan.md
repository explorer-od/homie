# Plan for 013 · Follow any request in the log, from arrival to answer

**Spec:** [spec.md](spec.md), approved by the owner. See [approval.md](approval.md).
**Read first:** the SPEC.md of [app](../../harness/app/SPEC.md), [ports](../../harness/ports/SPEC.md),
[adapters](../../harness/adapters/SPEC.md) and [runner](../../harness/runner/SPEC.md)

## Approach
The server's runtime is the one place every request passes, so it writes the lines. The parts it calls keep answering as they
do today, and the runtime reads what happened from those answers. A port holds the list of lines and fields and turns away
anything else. The adapter writes from a queue on a thread of its own, so a slow disk never holds up a request.

Considered and not chosen: Python's own `logging`. Any part could then write any sentence, and what someone said would sooner
or later be in it. Also not chosen: a line from inside every part, since each would need to be given the log and a trace.

## Applicable decisions
None are accepted. The "Diagnostics" row of [How we work](../../docs/HOW-WE-WORK.md#technical-stack) names this log.

## Boundaries and vocabulary
"Trace" is new in [the vocabulary](../../docs/VOCABULARY.md). The boundary map does not change. The runner may not see the log:
its jobs hand their lines to a function it is given, as they do today.

## Files
| File | Create or change | Its one job |
|---|---|---|
| `harness/ports/log.py` | Create | The list of lines, the port and its fake |
| `harness/adapters/file_log/` | Create | One file a day, its limits, and reading them back |
| `harness/app/request_log.py` | Create | The lines of one request |
| `harness/app/read_log.py` | Create | What `--log` shows |
| `harness/app/runtime.py` | Change | Say each step as it happens |
| `harness/runner/jobs.py` | Change, T02 | Hand over each fact about a job, with the request it belongs to |

## Between the parts
`LogPort.write(line, deadline_s)` and `LogPort.flush(deadline_s)`, which may raise `PortTimeoutError`. A line is a
`LogLine(at_s, event, trace, fields)`. The runner's result names the port error behind a failure in `error`.

## Order
T01, then T02, then T03. One at a time, each a pull request of its own.

## What could go wrong
- The log fails: the request goes on, and the missing lines are counted (R5).
- A line holds something private: it can't, unless a value fits an id's shape. The tests plant marker words everywhere.
- Going back a version: the files in `logs` stay where they are and nothing reads or deletes them.
