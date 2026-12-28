# Plan for 014 · Tested and proven, with nothing guessed from names

**Spec:** [spec.md](spec.md), approved by the owner. See [approval.md](approval.md).
**Read first:** the SPEC.md of [tellback](../../tellback/SPEC.md), [records](../../harness/records/SPEC.md) and
[adapters](../../harness/adapters/SPEC.md)

## Approach
The tags come first, because everything else hangs on them. Then the program learns one thing at a time: what is claimed, what a run shows, what a break
proves, and what a reviewer said. Each piece works alone and says honestly what it doesn't know yet, so a rule can only climb as far as the
pieces that exist. The page changes last, when there is something true to show. Records and its store are the only part that is started.

Considered and not chosen: one large pull request, which nobody can review; and notes in a file beside the tests, which would drift from them.

## Applicable decisions
None are accepted that apply. The exception in constitution rule 15 holds for `tellback/` and `.tellback/`.

## Boundaries and vocabulary
Nothing in Homie loads `tellback/`. "Tag", "break", "counter-test", "claimed" and "started" belong to Tellback, and its own documents explain them. Tests
in Homie carry a plain pytest marker.

## Order

| Pull request | What you get | Folders | Needs |
|---|---|---|---|
| **T01** Tags and Hypothesis | Homie's tests may carry `proves` and `still_works`, and Hypothesis is locked, for tests only | `pyproject.toml` `uv.lock` `docs` | Spec merged |
| **T02** What is claimed | `tellback claims`: every rule of a started part with its six kinds, and which tests claim it. A tag for a rule or kind that doesn't exist fails | `tellback` `.tellback` | T01 |
| **T03** What a run shows | The facts of each kind, and the stand-ins, from the run | `tellback` `.tellback` | T02 |
| **T04** Breaks | One break for each rule, R6 and the counter-test | `tellback` `.tellback` | T03 |
| **T05** Reviews | Saved reviews, and when evidence and reviews end | `tellback` `.tellback` | T04 |
| **T06** The page | The new states in place of the 13 questions, and the label of R16 until then | `tellback` | T05 |
| **T07** Records, tagged | Tags on today's tests, their breaks, and the first reviews | `harness/records` `harness/adapters` `.tellback` | T04 |
| **T08** Records, the missing kinds | Random orders for REC-3, very much, and what else is open | `harness/records` `harness/adapters` | T01, T07 |
| **T09** The CI job | `tellback check` in a job of its own. It stops no merge | `.github` | T06, T07 |

T02 to T05 follow one another. T08 can run beside T03 to T06.

## What could go wrong
- **Two people change the same file.** Work on spec 006 changes the Front door and the Registry. Nothing here touches those two.
- **A tag is taken for proof.** Until T05 the program never says more than "claimed".
- **It gets slow.** Only the tests with a tag run again, and a break only runs the tests that go through its place.
- **Going back.** Each piece can be reverted alone. What removing all of it takes stands in R15 of the spec.
