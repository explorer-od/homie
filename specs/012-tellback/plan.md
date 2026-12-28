# Order of work for 012 · Tellback

**State:** an outline to read beside the [approved spec](spec.md). Exact files and tests follow with each pull request. The work is
parked until the owner picks it up again.

**The trial.** A prototype in Python plays nine of Homie's everyday scenarios on the real web server, the real encrypted store, the
real clock and the real log. The pull requests below bring it in piece by piece.

| Pull request | What you get | Folders | Needs |
|---|---|---|---|
| **T01** Constitution rule 15 | The exception below, in a pull request of its own | `CONSTITUTION.md` | Spec approved |
| **T02** Homie's checks learn the folder | `tellback/` is known, and nothing in Homie may use it | `tools` | T01 |
| **T03** Method and skill file | AI writes the next change with six fields and sources. No program needed | `.claude` `AGENTS.md` `docs` | T01 |
| **T04** The map | Parts, areas, rules, contracts and tests, and the project's own words, icons and look | `tellback` `.tellback` | T02 |
| **T05** Scenarios | The tests that play them, with their labels. Homie gains these tests even without Tellback | `harness/app` | T02 |
| **T06** Runs | The live page: play a scenario, see its data, log lines and tests, or say something yourself | `tellback` | T04, T05 |
| **T07** Health | Tests by level, questions per part, and faults put in on purpose | `tellback` | T06 |
| **T08** `tellback check` | Gaps, overrides, six fields, sources and secrets in an export | `tellback` `.tellback` | T04 |
| **T09** `tellback review` | Old and new code side by side, beside what was asked | `tellback` | T07, T08 |
| **T10** Homie uses it | The commit hook and the CI job | `tools` `.github` | T09 |

T04, T06 and T09 are likely to need more than one pull request to stay readable.

## Constitution rule 15: the proposed words
> **Temporary exception for Tellback.** `tellback/` and `.tellback/` may be built inside this repository for Homie alone, until
> ten Homie pull requests have been reviewed with it or 90 days have passed since spec 012 was approved, whichever comes first.
> Then the owner decides: it moves to a repository of its own, or it is removed. Nothing in Homie may use or depend on
> `tellback/`. All other rules hold for it.

## What was measured
On cloud machines with four cores, on 27 December 2026.

| | Trial | Goal |
|---|---|---|
| Homie, structure check in the first trial | 0.8 to 1.1 s | Under 1 s |
| Nine scenarios, 29 routes, played and recorded | About 15 s | - |
| Page of all scenarios with health | About 7 MB, one file | Opens at once |
| Review of one pull request, old and new code, 28 routes | 90 to 120 s | Opens before the tests end |
| Breaking one place on purpose and running its nearest tests | Seconds each, some over a minute | Changed places first |

A map of a very large project (21,352 Python files) took the first trial 174 s and 5.2 GB, with 1,656 boxes on one screen. Rust read
the same files in 7 to 9 s. That is the case for Rust later. Homie doesn't need it.

**What the trial found in Homie.** The documents of the planner and the delivery say that they aren't built, but both run. 26 answers of
the health view were checked by hand, and 4 were wrong. The questions were made more exact since, but not all answers have been checked.

**Corrected.** This plan said that Homie's own log gives a full disk the wrong name. That was wrong, and the fault was in the trial:
its test only put a limit on the size of files, which isn't a full disk. On two small disks that were really full, Homie logged
"StorageFullError", as it should. The test was taken out.

## What was taken from the owner's two reviews, and what wasn't
| Point | Taken? |
|---|---|
| Three layers that can run alone | Yes |
| Python first, Rust and a repo of its own later | Yes. The trial on two other projects waits too, so it is no longer needed to finish the first version |
| Tested and proven as two words, and never judge from the page alone | Yes |
| No edits to Homie's comments | Yes, as a rule for the product. The trial did reword comments in Homie's code, and those edits aren't carried over |
| Secrets without a visible start | Yes, and the trial does it now. So does the check on an export |
| Every test in CI, and Critical folders never folded | Yes |
| Leave the step by step view of the code out, or optional | No. It is what the owner asked for first, and the run is recorded without touching the code. It stays off outside a test |
| Read only Homie's own log lines instead of recording a run | No. A log leaves private values out on purpose, so it can't show the data that passes. The log view does show only Homie's own lines |
| Richer log lines for test runs | No. Tests would then show a log that nobody has after release |
| AI drafts the six fields from a plain message | Yes. They show as not confirmed |
| A map for a repo with no notes | Yes. Notes proposed by an AI are on the roadmap, as proposals only |
| Look at what goes into a part, what comes out and what is stored, instead of inside a library | Yes. The trial does it after a request. Before and after is not built |
| Results of other tools (SARIF), made-up inputs, lists of break attempts | On the roadmap, with the other checks that a user can choose |
| A trace passed on across programs, by a header that Homie sends | On the roadmap. It changes Homie, so it needs a Homie spec of its own |
| A schema and a format file before anything else | No. The format is written down when the second layer has settled it |

## What could go wrong
- **A page that looks right and isn't.** Values are looked up in their runs, saving is switched off on purpose, and an independent
  review stays beside it.
- **Filling fields only to pass.** Assumptions stand first, and quoted words stand beside the line they are used for.
- **Too many questions.** On 53 merged pull requests the first trial asked 46 in total, and 38 got none. If it grows, drop
  questions, don't mute them.
- **Recording slows the code.** A tight time limit can pass or fail only because it is watched. The same tests also run unwatched in CI.
- **Going back.** Homie doesn't need Tellback to run. Removing the hook, the job and two folders undoes it.
