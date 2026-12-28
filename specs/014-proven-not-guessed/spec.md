---
id: 014
title: Tested and proven, with nothing guessed from names
status: approved
owner_approved: 2026-12-28
folders: [tellback, .tellback, .github, harness, tests, items, tools, docs, specs, pyproject.toml, uv.lock]
contracts: none in Homie. Tellback's own format gets the tags, the breaks and the reviews
risk: Critical
---
# 014 · Tested and proven, with nothing guessed from names

Every line says where it comes from: **asked** (the owner asked for it), **review** (from the owner's review of this draft),
**measured** (tried on Homie, see [measured.md](measured.md)), **rule** (Homie already asks for it), or **assumed** (an agent chose it,
so check it first).

## Why
Tellback's health view asks the same 13 questions of every part and picks the tests that answer them by words in their names.
The owner finds that not good enough: a name is a promise, not evidence. Homie shows why. The only test named after REC-6,
"every file has its own key", runs on a store in memory that has no files and no keys. The test that does prove it carries
the name of another rule. *(asked, measured)*

## What will be true afterwards

**What is asked**
- **R1** No name and no pattern decides what a test covers. Its author puts a tag on it: the rule it is about, and which of the six
  kinds below. The tag is a plain pytest marker, such as `proves("REC-3", kind="many steps")`, and is read from pytest itself. *(asked)*
- **R2** The questions for a part are the rules in its own `SPEC.md`, each asked for the six kinds. Folders without code, like
  the hardware, are not asked. *(asked. Without code: assumed)*
- **R3** Only two things can fail the check: an open question in a part that has been **started**, and what a change itself adds, edits
  or makes out of date. A part is started when the owner's list in `.tellback/` names it, and the first one is Records, with 36 questions.
  Every other part reads "not started". It is counted in plain view and never fails. *(review)*

**What counts**
- **R4** A tag alone counts for nothing. The page calls it **claimed**. *(asked)*
- **R5** Each rule has its **break** written down: a small change to the code that takes away the very thing the rule demands, made at
  the place where the code keeps it, in whatever folder that is. For REC-6 it is "every home gets the same key", in the store. The break belongs
  to the rule and not to the test, so nobody picks an easy one for their own test. *(review)*
- **R6** A break that stops more than the rule is refused. The tagged test must fail at a check of its own, not from an error in the
  code. And of the other tests that run that place, more than half must still pass. Tests tagged with the same rule don't count
  as others, since they should fail too. *(review. How: measured. Half: assumed)*
- **R6a** With fewer than three such others, their number says nothing, and with none the check would pass by itself. Then the rule needs a
  **counter-test**: it runs the same place, asks for something that the rule allows, and passes with the break in and without it. Its tag is
  `still_works("RUN-5")`, and it is reviewed like any test. Without one, the page says "break not checked" and the rule is tested
  at most, never proven. *(review. How: measured. Three: assumed)*
- **R7** Someone who didn't write the test reviews it: is the tag right, does the test mean something or is it there for show, and
  does the break take away what the rule demands, no more and no less? The answer is saved with one sentence of reason. *(asked)*
- **R8** **Tested** means: the test passes, the facts of its kind are in the run, and a review holds. **Proven** also means that the
  test noticed the rule's break, and that it puts nothing in the place of any real part. The last is what spec 012 says, unchanged. *(asked, review)*
- **R9** Each rule and kind shows one of: proven, tested, claimed, out of date, not tested, or doesn't apply. "Doesn't apply" needs a reason
  that a person can check, and a review like any tag. Today's tests all start as not tested. *(asked)*

**When it ends**
- **R10** The **evidence** ends as soon as anything changes that the test ran, in any folder. The page says "out of date" until a program has
  played the test and the break again. No person is needed for that. *(review)*
- **R11** The **review** ends when one of these changes: the test, a helper it uses, the words of the rule, the break, or the code at the place
  the break names, in whatever folder. Any other change to code that the test ran is listed on the review page, beside
  the test. *(review. Not ending the review for all code: assumed, see the first question)*

**What a run can tell**
- **R12** A program checks each kind's own facts in the run, as the table below says. If they are missing, the tag fails. If they are there,
  that proves nothing by itself: the web server alone makes things overlap. *(measured)*
- **R13** A stand-in is told by what ran. It does the job of one of Homie's ports, but none of the project's real starts ever uses it. A
  function that a test swaps for another counts too. The project lists its real starts, among them one with an AI model and one with a tool server.
  What hides behind a library, like a model that the test wrote itself, can't be told this way. The author names it in the tag,
  and the reviewer looks for it. *(measured)*

**Homie stays free of it**
- **R14** "The check" in this spec is always Tellback's own command, in a CI job of its own. It isn't part of Homie's `./check`, and
  Homie's checks don't wait for it. Whether a red one stops a merge is a setting on GitHub that only the owner changes. *(review. Rule 15)*
- **R15** Tellback can be removed in one pull request: its folder, `.tellback/`, its CI job, and the three places in Homie's own tools that name it (a row in the
  boundary list, a line in `pyproject.toml`, one test). The tags may stay. They load nothing from Tellback, change nothing in a run, and still
  tell a reader which rule a test is about. A line in `pyproject.toml` explains them to pytest, and stays with them. *(review, measured)*
- **R16** Until this is built, the page says over its health view that the tests were picked by words in their names. *(assumed)*

## What this changes in spec 012
Spec 012 stays as it was approved. Approving this one replaces three things in it, and nothing else:

| In 012 | From then on |
|---|---|
| R5: how a part copes with errors, retries, waiting, limits and private data decides its health | The rules of the part and the six kinds decide. How it copes stays on the page, as information |
| R9: every gap fails until the repo gives a reason | Health questions fail only as R3 here says. Everything else in R9 holds |
| No packages beyond those Homie has, and made-up inputs on the roadmap | One package, for tests: Hypothesis |

R3 and R6 of spec 012, about stand-ins and about proven, are not changed.

## The six kinds
All six are *asked*. How each is shown is *assumed*, and what was tried is in [measured.md](measured.md).

| Kind | How it is really done | What the run must show | What it can't show |
|---|---|---|---|
| **At once** | Several processes start at one signal, on the real encrypted store, for many rounds. The rule's break takes the lock away | One function of the part, running at the same time in two threads or processes | That it never goes wrong. Only that it didn't in this many rounds |
| **Broken line** | A small disk that is really full, and the process ended at each write. For an outside service, a small server on this computer that cuts off, says nothing, or refuses | An error that came from the system and not from the test, or a process that ended in the middle | How the real service fails. That server is a stand-in, so such a test is "tested" at most |
| **Many steps** | Hypothesis makes up orders of add, change, undo and restart, and compares the store with a plain list after each step | The orders that ran. Three changes in a row are in half of Homie's tests, so this fact alone says little | Orders that it didn't try |
| **Another's data** | Two homes with the same names and ids. Each operation that takes a home is called with the other's id, over the real door too | One id, used with two homes, and that no operation was left out. The project says which fields hold the home and the id | A way in that isn't an operation, like a log file. That needs its own test |
| **Very much** | 5, 1,000 and 100,000 entries in the real store. Reads are counted, time and memory measured | That reads don't grow with the entries, and that it ends within the code's own time limit | A slower computer, or many people at once for days |
| **Again** | The same message twice: one after the other, at once, after a restart, and after a lost answer. Then with another patch's key | One id, given twice to the same function | A message that somebody copied and the real key |

## Who settles what
- **mutmut** breaks the code in many small ways and runs only the tests with this tag. It finds what a rule's break forgets. It leaves out
  functions with a decorator, and in Homie's store that is where the lock is. *(measured)*
- **Hypothesis** tries many inputs and orders. It does one thing after another, so it says nothing about "at once". It also misses things by
  chance, so its test must notice the rule's break ten times out of ten. *(measured. Ten: assumed)*
- **The reviewer** alone can say that the test tries what the rule's words mean, that the break is the right one, that the amounts are
  realistic, and that a "doesn't apply" is true.
- **Nobody can check by program that author and reviewer are two.** Agents share the names on their commits. The page therefore writes "reviewed,
  as they say themselves". In a Critical folder, each new break and review stands on the review page in plain words, and
  counts only once the owner has approved that merge. *(review. The owner's part: rule)*

## Examples
| | Given | When | Then |
|---|---|---|---|
| Works | A tagged and reviewed test for REC-1, another's data | The page opens | "Proven", with the test, its run, the break it noticed, and the review |
| Works | A change to the Planner, which nobody has started | The check runs | It passes, and the page says "not started" |
| Refused | A tag "at once" on a test that does one thing after the other | The check runs | It fails: "nothing ran at the same time" |
| Refused | A break that raises an error at the top of the function | The check runs | It fails: "this break stops everything, not only the rule" |
| Refused | RUN-5 has one test and no counter-test, and the break refuses every container | The page opens | "Break not checked". It isn't proven, though its test failed at its own check |
| Breaks | Someone makes the store give every home the same key | The page opens | REC-6 is out of date at once, in Records, though the change is in another folder. Played again, it fails |
| Breaks | Tellback is removed as R15 says | `./check all` runs | Everything passes as before |

## Failure
If a run or a measurement can't finish, the page says "not measured" and why. It keeps no older answer as if it were new.

## Touches
- **Tests:** only tags are added to today's tests. No test's checks change for this. *(assumed)*
- **A new package:** Hypothesis 6.179.0, with sortedcontainers 2.4.0, for tests only. mutmut 3.10.0 is already there.
- **Breaks and reviews** are kept in `.tellback/`. A person or an agent writes them, so they are not generated.

## Order of work
1. Tags, breaks, reviews and their check, on Records and the store that keeps its promises. The label of R16 comes with it.
2. The six kinds there, each with its own way of doing it.
3. The owner looks at it, and decides whether the Gate, the Runner and the Front door follow, one pull request each.

## Not included
- A score in percent. The counts stay counts, with the open ones named.
- Proof that a part has no mistakes. No test gives that.
- Checks that a project makes up itself. That is on the roadmap.

## Privacy and safety
Everything runs on the computer that starts it. Tests use invented homes. Reviews hold no message, key or entry.

## Questions for the owner
Approving this spec also says yes to these. Change any of them before approving.

1. **A review doesn't end for every change to code that its test ran** (R11). The evidence does. If the review did as well, half of the merges
   would have ended 35 of every 100 reviews or more, and a review that is asked for that often soon becomes a stamp.
2. **A red Tellback job doesn't stop a merge** until you set it so (R14).

## How we'll know
The REC-6 test in memory reads "claimed" at most, and the right one reads "proven". Take the lock out of the store, or let every home
share one key: the page turns that rule from proven to failing, and names it. Remove Tellback as R15 says: Homie's own checks still pass.
