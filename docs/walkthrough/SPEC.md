# docs/walkthrough

An interactive 3D walkthrough of Homie, built from the code of the repo it sits in.

| | |
|---|---|
| Level | **Documents** |
| Proof needed | Structure, links and agreement with the code |
| Who approves a change | Another agent |
| State | Draft spec. Previewed locally in Chrome |

## Owns

- The page: its pictures, its words and its way of moving around
- The build that reads the repo, and the recorder that runs Homie's own code with its stand-ins
- The check of a checkout: expected against actual, on the page and in a terminal
- Hand-written sentences in `words/`, each tied to a place in the code

## Must never

- Be used by Homie, its image or `./check`
- Hold a real home's data, or a key beyond its first four letters
- Show something as built that is only designed

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/adapters](../../harness/adapters/SPEC.md), [harness/app](../../harness/app/SPEC.md), [harness/ports](../../harness/ports/SPEC.md), [harness/runner](../../harness/runner/SPEC.md)
- **Used by:** nothing
- **What others see:** a page, made by one command

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| WLK-1 | Every name in the page leads somewhere. | Remove a function that is still named |
| WLK-2 | The page shows the repo it is built from. | Rename a function and build again |
| WLK-3 | A hand-written sentence whose place in the code is gone is marked and listed. | Remove the words it points to |
| WLK-4 | A recording holds at most the first four letters of a key. | Record a call that takes and returns one |
| WLK-5 | Only the approved file of the outside library is used. | Offer a file with one byte changed |
| WLK-6 | The check of a checkout calls a run passed only if it does what is expected, names the first difference, and shows a known fault as a known fault. | Change an answer, a step and what is stored |
| WLK-7 | Only the page on this computer can ask the walkthrough to run something. | Ask with another site's name |
| WLK-8 | Each behaviour claim has a stable ID, source location and executable test with an independently specified expected outcome. Include claims in captions, diagrams, detail sheets and known gaps. | Change the implementation and regenerate the recording. The independent assertion must fail. |
| WLK-9 | Every implemented scenario has an end-to-end test through its public entry point in local Docker. Check replies, durable state and relevant forbidden effects. Cover applicable refusal, failure, concurrency, retry and restart paths. | Return success while dropping the write or sending the answer to another patch. |
| WLK-10 | Each result identifies the exact source, tests, configuration and walkthrough content used, including dirty files. Only a passing run for matching inputs verifies a claim. | Edit a tracked file without changing HEAD or the number of changed files. |
| WLK-11 | Every PR must refresh affected evidence and run the verification check before merge. Missing, stale, failed or skipped evidence for a present-tense behaviour blocks verification. | Delete a test while retaining its name in the claim record. |
| WLK-12 | Label planned steps, illustrations and stand-ins at the point of use. Verify claims of current limitations with a reproducer. Link design intent to its spec and define an acceptance case. | Mix a simulated price lookup with an imagined cart change and check each step's label. |
| WLK-13 | Everything in the page has one name and one number, both from `words/names.json`. | Use a name that is gone, or one number twice |
| WLK-14 | Every inner part of a function is told in a plain sentence, never as a bare line of code. | Statements of every kind, and odd ones |

## When things go wrong

| If | Then |
|---|---|
| Homie's code changed so much that it can't be recorded | The build stops and names what to repair. The last page stays |
| The library can't be fetched, or differs | The build stops. The last page stays |

## Testing

Unit tests use a small invented repo. The separate `check/docker` verifies the checkout and replays the recorded cases.
The Node check follows links in a simulated browser without rendering pixels. See [README](README.md) for limits.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
