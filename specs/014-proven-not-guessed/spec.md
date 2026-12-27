---
id: 014
title: Tested and proven, with nothing guessed from names
status: draft
owner_approved:
folders: [tellback, .tellback, harness, tests, items, tools, docs, specs, pyproject.toml, uv.lock]
contracts: none in Homie. Tellback's own format gets the tags and their reviews
risk: Critical
---
# 014 · Tested and proven, with nothing guessed from names

Every line says where it comes from: **asked** (the owner asked for it), **measured** (tried on Homie, see
[measured.md](measured.md)), **rule** (Homie already asks for it), or **assumed** (an agent chose it, so check it first).

## Why
Tellback's health view asks the same 13 questions of every part and picks the tests that answer them by words in their names.
The owner finds that not good enough: a name is a promise, not evidence. Homie shows why. The only test named after REC-6,
"every file has its own key", runs on a store in memory that has no files and no keys. The test that does prove it carries
the name of another rule. *(asked, measured)*

## What will be true afterwards
- **R1** No name and no pattern decides what a test covers. Its author puts a tag on it: the rule it is about, and which of the six
  kinds below. The tag is a pytest marker, such as `proves("REC-3", kind="steps")`, and a program reads it from pytest itself. *(asked)*
- **R2** The questions for a part are the rules in its own `SPEC.md`, each asked for the six kinds. A tag for a rule or a kind that
  doesn't exist fails the check. *(asked)*
- **R3** A tag alone counts for nothing. The page calls it **claimed**. *(asked)*
- **R4** Every tag is reviewed by someone who didn't write the test: is the tag right, and does the test mean something, or is it there
  for show? The answer is saved with one sentence of reason, a way to break the code that this test would notice, and who said
  so. For a Critical folder it is a different model, and the owner can overrule any answer. *(asked. The model: rule, REVIEW.md)*
- **R5** A review ends when the test changes, a helper it uses changes, or the code changes that it runs in the folder that owns the
  rule. The page then says **out of date**. A program compares them, so nobody has to remember. *(asked. "In the folder": assumed)*
- **R6** A program checks each kind's own facts in the run, as the table below says. A tag "at once" on a test where nothing
  overlapped fails, whoever reviewed it. *(assumed)*
- **R7** **Proven** needs all four: the test passes on real parts, its kind's facts are in the run, the code was broken on purpose and this
  very test noticed, and a review that still holds. **Tested** is the same without the third. *(asked)*
- **R8** Each rule and kind shows one of: proven, tested, claimed, out of date, not tested, or doesn't apply. "Doesn't apply" needs a reason
  that a person can check, and a review like any tag. Not tested is the start for everything, today's tests included. *(asked)*
- **R9** A stand-in is a part that the real start command never loads. The run shows which ones a test used, and the page names
  them. A rule tested only with a stand-in for the part that keeps it is never proven. *(asked. How it is told: assumed)*
- **R10** Until this is built, the page says over its health view that the tests were picked by words in their names. *(assumed)*

## The six kinds
All six are *asked*. How each is shown is *assumed*, and what was tried is in [measured.md](measured.md).

| Kind | How it is really done | What the run must show | What it can't show |
|---|---|---|---|
| **At once** | Several processes start at one signal, on the real encrypted store, for many rounds. Then the lock is taken out of the code: the test must fail | Two calls inside the part overlapped, and what is stored afterwards | That it never goes wrong. Only that it didn't in this many rounds |
| **Broken line** | A small server on this computer cuts off before, halfway and after the reply, says nothing, or refuses. A small disk that is really full. The process is ended at each write | Where it broke, every try with its time, and what was saved | How the real outside service fails. The server is a stand-in and is marked |
| **Many steps** | Hypothesis makes up orders of add, change, undo and restart, and compares the store with a plain list after each step | The orders that ran, and that the rule's own step was among them | Orders that it didn't try |
| **Another's data** | Two homes with the same names and ids. Each operation that takes a home is called with the other's id, over the real door too | Both homes, and that no operation was left out. The list comes from the code | A way in that isn't an operation, like a log file. That needs its own test |
| **Very much** | 5, 1,000 and 100,000 entries in the real store. Reads are counted, time and memory measured | That reads don't grow with the entries, and that it ends within the code's own time limit | A slower computer, or many people at once for days |
| **Again** | The same message twice: one after the other, at once, after a restart, and after a lost answer. Then with another patch's key | One result in the store, one call to the outside | A message that somebody copied and the real key |

## Who settles what
- **mutmut** breaks the code in small ways and runs only the tests with this tag. It shows that a test notices. It leaves out functions with
  a decorator, and in Homie's store that is where the lock is. So Tellback breaks those itself, as it already does. *(measured)*
- **Hypothesis** tries many inputs and orders. It does one thing after another, so it says nothing about "at once". It also misses things by
  chance, so before such a test counts it must find a planted mistake ten times out of ten. *(measured. Ten: assumed)*
- **A program** also runs each test with its own checks taken out. If it notices just as much, the page asks the reviewer to look for
  a test that is there for show. It is a hint and never a verdict. *(measured)*
- **The reviewer** alone can say that the rule's words are what the test tries, that a stand-in is fair, that the amounts are realistic, and
  that a "doesn't apply" is true.

## Examples
| | Given | When | Then |
|---|---|---|---|
| Works | A tagged and reviewed test for REC-1, another's data | The page opens | "Proven", with the test, its run, the mistake it noticed, and the review |
| Refused | A tag "at once" on a test that does one thing after the other | The check runs | It fails: "nothing overlapped in this run" |
| Refused | A test's author reviews their own tag | The check runs | It fails, and names the author and the reviewer |
| Breaks | Someone edits `undo` | The page opens | Its reviews read "out of date", and what was proven no longer is |

## Failure
- If a run or a measurement can't finish, the page says "not measured" and why. It keeps no older answer as if it were new.
- A gap fails the check until the repo gives a reason. It then shows as a warning, as in [spec 012](../012-tellback/spec.md).

## Touches
- **Tests:** only tags are added to today's tests. No test's checks change for this. *(assumed)*
- **A new package:** Hypothesis 6.179.0, with sortedcontainers 2.4.0, for tests only. mutmut 3.10.0 is already there.
- **Reviews** are kept in `.tellback/`. They are written by a reviewer, so they are not generated.

## Order of work
1. The tags, their check and the reviews, on Records and its store.
2. The six kinds there, each with its own way of doing it. Homie lacks "very much", and random orders for REC-3.
3. Gate, Runner and Front door. Then every other part, one pull request each.

## Not included
- A score in percent. The counts stay counts, with the open ones named.
- Proof that a part has no mistakes. No test gives that.
- Proof that the author and the reviewer were really two. The program compares the names in the commits and in the review. An agent could
  write a false one, and the owner sees both.
- Checks that a project makes up itself. That is on the roadmap.

## Privacy and safety
Everything runs on the computer that starts it. Tests use invented homes. Reviews hold no message, key or entry.

## Questions for the owner
None open. The lines marked *assumed* are the ones to look at.

## How we'll know
The REC-6 test in memory reads "claimed" at most, and the right one reads "proven". Take the lock out of the store, or let every home
share one key: the page must turn that rule from proven to failing, and name it.
