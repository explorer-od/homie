# tellback

Shows what a codebase does, from its code, its tests and what they really do. This is a prototype, for feedback.

## Try it

From the project's own folder:

```
uv run python -m tellback open
```

It opens a page on this computer and on no other. Press **Run it**: that plays the scenario's real tests with the code in this folder, and shows step by step what each part got, checked and passed on. When a file changes, it reads the code again and plays the tests that used that file. It asks again after a pull or a change of branch, because then the code may be somebody else's.

`export FILE.html` saves a copy that opens without this program. `check` plays every scenario and fails when something doesn't fit. `health` runs all tests, breaks each part on purpose in a copy of the project, and says which questions are proven: it takes a while the first time, and afterwards it only breaks what changed.

## What a person writes

Only what a program can't know. Who asked, what they said, what came back and what is there afterwards are read from the run.

- **A test file** that plays a scenario has a title in its first line, and `Scenario:` with a short name. `Order:` says where it stands on the page.
- **A test** in it has a title in plain words, and a `Kind`: works, refused, breaks, again.
- **`.tellback/`** holds the project's own lists: the areas, the kinds and how values are said, where its log is, the drawings, the look, and the command that plays a language's tests.

A scenario runs the real thing. One that puts a fake in the place of a real part is refused, by the names that such code uses.

## The plan

**The plan** shows what was asked for and what git shows was built: each plan with its approval, its tasks, the merge or branch of each task, and each thing asked for with the tasks that name it. It lists what doesn't fit: records that git doesn't agree with, plans with no tasks, and things that no task names. "Merged" says that a change under that task's name went into the main branch. It never says that what was asked for is true.

Name the files in `.tellback/plans.toml`, or no plan is shown:

```toml
asks = "specs/*/spec.md"     # the files that say what should be built
main = "origin/main"         # where finished work lands, as last fetched
```

Everything else has a usual value in [plans.toml](plans.toml): how a task, a requirement, a branch and a merge are written, and which words mean approved or done. Copy a line to change it.

## The tests

**The tests** lists every test with the rule in its name, how many checks it makes, how it ended and the command that runs it again. It points out a test in which no check was found, one whose only check is always true, one that does the same as another, and one that is named after no rule. A name is what the author claims. It isn't a proof, and the page says so.

## The first page

One picture holds every part once. A part stands above the parts it uses, and each line is an import that stands in the code. Choose a part to see both sides, each with its file and line. Groups that never touch are drawn apart, and parts that use each other in a circle are named.

The numbers above it are lenses. Each colours the same picture by one question: who uses whom, what is built, which written rules have a test, what is proven, what a walkthrough went through, and in a review what the change touches.

**Is everything here?** adds up every file of the project once, and says so in red if the sum doesn't fit. Below it stands what the page can't know: code in a language whose imports aren't read yet, code that chooses what it loads while it runs, imports of a file that is gone, parts that nobody described, and tests that belong to no rule. Only Python's imports are read today. What goes over a network, through a file or by starting a program is no import, so it has no line.

A result that was measured with older code is called out of date. It is never shown as "no test".

## Your own page

`.tellback/page.toml` changes the order and the names of what a page shows, the lenses (`lenses`), how a walkthrough is played (`[walk]`), and the commands that it gives. The usual ones are in [page.toml](page.toml). What doesn't agree, what the page rests on, the health of the parts, what is proven and the log can be moved, but not left out. A line that is wrong is named on the page, and the usual value is used.

### Toolkits

A toolkit is one file with colours, corners, words, drawings and marks. **The toolkit** page shows every one, lets you try it without saving anything, warns about colours that are hard to read, and gives you the lines to copy.

| File | What it holds |
|---|---|
| `.tellback/kit.toml` | `use = "workshop"`: which toolkit. Shipped: workshop, night, paper, contrast |
| `.tellback/NAME.kit.toml` | A toolkit of your own, to share between projects |
| `.tellback/look.toml` | Colours, six tones, font, size and `round`. Wins over the toolkit |
| `.tellback/icons.toml` | Your own drawings, as lines on a 24 by 24 field |
| `.tellback/marks.toml` | Which drawing and tone an area or a part gets. The first line that fits wins |

In a walkthrough, the arrow keys go forth and back, down goes inside a step and up comes out, space plays, and `d` opens the details.

## What it checks

`check` fails when a test fails, when a label doesn't fit the run, when an answer doesn't agree with what is really there, and when the page holds a value that its own run never saw. It warns when something is saved or fails and no line of the program's own log tells of it, and when a log line holds a private value. The page shows the lines that the program itself wrote, and no others.

A result counts only as long as every file that its run used is the same. What is missing is named as missing: a route without a log line, a file that no scenario goes through, a part that wasn't measured.

## Health

Each part answers the questions that its kind of work asks for: wrong input, not allowed, something breaks, too slow, trying again, and more, in `tellback/questions.toml`. A question is proven when every place in the code that deals with it was reached by a test, and that test failed when the place was broken, with nothing in the place of a real part. It is a count with the open ones named, never a grade. A project adds or changes questions in `.tellback/questions.toml`, and a person can write in `.tellback/skips.toml` why one doesn't apply.

## Claims

`claims` lists the rules of each part that is named in `.tellback/started.toml`, and asks every rule for the six kinds of trouble in `tellback/kinds.toml`. A test says which question it tries to answer with a tag that its author puts on it, and nothing is read from its name:

```python
@pytest.mark.proves("ABC-1", kind="many steps")
```

A test tagged `still_works("ABC-1")` shows that what the rule allows goes on working. A tag for a rule or a kind that doesn't exist fails, and so does one that says something twice or too much. When `.tellback/languages.toml` doesn't say how to read the tags, or leaves out tests of a started part, or pytest leaves out a test that is written in one of its files, it fails without a count, because a claim that nobody looked for isn't a missing test. It doesn't matter how the test was left out: picked away (`-k`, `-m`, `--deselect`), ignored, skipped as a whole file, or taken out by a plugin. It looks in files called `test_*.py` or `*_test.py` that git doesn't ignore, so a test that is made while pytest runs, or that is kept elsewhere, can still be missed. A question that no test claims is only told, and a part that isn't started is counted. A claim is never proof. What makes it proof is in [spec 014](../specs/014-proven-not-guessed/spec.md) and isn't built yet, so the health view still picks tests by their names.

`claims --run` also plays the tests that claim something, and looks in each run for what that kind of trouble leaves behind, also in the programs that the test starts. When it isn't there, the tag fails, because the trouble was never made:

| Kind | What the run has to show |
|---|---|
| at once | Two threads or programs in the same function at the same moment |
| broken line | An error of the disk or the line that nobody wrote into the test or the project, or a program that ended in the middle of its work |
| many steps | Three changes or more to what is kept |
| another's data | One id used for two owners, and every operation beside the ones that were tried, tried for two owners too |
| very much | A function that held 100,000 things, and 1,000 or fewer, each time within its own time limit |
| again | One id given twice to the same function, and not because one call passed it on |

What is there proves nothing yet: a web server alone makes things overlap, and the log writes from two threads. So the line names the function, for a person to judge. It can't see yet whether a function reads more when there is more, and an attack that shares no id with its victim isn't seen as another's data. `.tellback/run.toml` says which names hold the owner, the ids and the time limit, and which errors of a library mean that something outside is broken. Only counts and the names of functions are kept, never a value.

## How it works

`reader` and `parts` read the checkout. `record` plays the tests and writes what happens as lines, so that another language can have its own recorder. `tags` reads the tags, `happened` watches the tests that have one, `facts` looks for the six kinds in that, and `claimed` and `shown` put it next to the rules. `plans` and `catalogue` read the plan and the tests, `layout` the project's own order, and `overview` puts them beside the rest. `way`, `source`, `values`, `data`, `proof`, `logs` and `story` turn a recording into steps. `live` and `serve` keep the page up to date.

## Must never

- Change what a test checks, or how it ends
- Run a command that comes from the page
- Keep a recording in the project

### Compare test results in a change review

Run `python -m tellback review BASE --save /path/outside/project/review.html` on trusted code.
To compare two branches or commits without checking them out, name both:
`python -m tellback review BASE HEAD --save ...`.

The page opens with what to look at, in order. It then shows each walkthrough before and
after, the changed lines with those that no test ran, the rules that were added, reworded
or removed, and a draft of the change note. Ticks for "looked at" stay in your browser.
Press `?` on the page for the keys, and `/` to search.

- `--quick` plays the walkthroughs only. It runs no suite and breaks nothing, and the page says so.
- `--fresh` runs the old code's tests again. Without it, a finished run with nothing failed is
  used again while the old code, Tellback, the installed packages and every environment variable
  are the same. If a test of the new code then ends another way than in that run, the old code's
  tests run after all, since something else around the code may have changed.
- `careful = true` on an area in `.tellback/areas.toml` puts its changed files first.

On the live page (`review BASE [HEAD] --interactive`) a test or a walkthrough has a **Run**
button. It runs that test again on the old and on the new code and shows how each ended and how
long it took. A walkthrough plays the same test on both. A test from the Tests tab runs as each
version has it. What a test prints isn't kept, because it may hold a secret.

A walkthrough that ends the same but gets there another way is told apart from one that
ends differently. One that is skipped now says why, and isn't counted as failed. One that passes
without running any of the project's code is shown with its result, and that there are no steps to
compare. A walkthrough that differs from run to run says nothing about the change.
A full review plays a doubtful walkthrough again on each side, three times in all,
and one that still ends differently up to five times more. A value
that looks like an id counts when each version repeats its own. A value that the old code varies by
itself, such as which of two requests came first, isn't blamed on the change. One that only the new
code varies is. `--quick` doesn't do this, and the page says so. A name that git doesn't know is refused.

Use a clean checkout. This runs each revision's configured suites before borrowing scenarios.
Configure `suite`, `files` and `reach` in `.tellback/languages.toml`. A historical checkout
without metadata can borrow today's configuration. Full suites can take several minutes.
The optional `--extra-tests /path/to/test_checks.py` runs a trusted file on the head alone.
The report lists those results separately.

Expand a test to see which edited lines it reached. Download the JSON to compare full
runner IDs, phase times and line references. Test IDs can include parameter values.
Use safe IDs and inspect exports before sharing. Missing records do not establish deletion.
A recorded hit establishes execution only. Check the assertion and the deliberate edits
before relying on it. Local reports are unsigned and can include working tree changes.

### Writing readable cases

Name the starting condition, action and observable result. For example,
`test_removing_the_last_phone_clears_patch_assignments`. Give each parameter
a descriptive ID such as `storage_full_during_cleanup`. Tellback expands
underscores for display and retains the runner ID for reproduction.

### Choose what belongs on the repository map

Create `.tellback/files.toml`. Put specific exceptions first. The first matching
rule wins. Use repository-relative paths, * for one segment and ** for nested folders.

```toml
[[rule]]
role = "tests"
paths = ["**/test_*.py", "qa/**"]

[[rule]]
role = "archive"
paths = ["src/retired/**"]

[[rule]]
role = "runtime"
paths = ["src/**/*.py"]
```

Roles are runtime, tests, docs, tools, generated, config, archive and other.
Unmatched paths use naming conventions. Inspect file assignments shows the
matching pattern or fallback for each path. Runtime describes intended use.
The runner's suite selection and execution evidence come from the language adapter.

### Describe a shared boundary

Additional roles include helper, contract, interface, fixture and migration.
For a shared definition, list the component IDs on each side in the matching
rule. Use the IDs from areas and component folders. Give each published
operation its own string. Keep paths narrow for distinct operations.

```toml
[[rule]]
role = "contract"
paths = ["schemas/order.schema.json"]
provider = "orders"
consumers = ["checkout", "delivery"]
provides = ["OrderCreated", "OrderCancelled"]

[[rule]]
role = "interface"
paths = ["src/ports/storage.py"]
provider = "src/ports"
consumers = ["src/records"]
provides = ["save", "read"]

[[rule]]
role = "helper"
paths = ["src/helpers/**"]
```

The review also reads Used by and What others see from SPEC.md.
Those declarations describe allowed dependencies. Use line evidence to
check which operations ran. A rename may appear as a removal and addition.

### Connect requirements to test groups

Use a stable ID per independently checkable condition. Existing SPEC.md rule
tables and test_reg3_... names link automatically to REG-3. Give boundaries,
failure modes and acceptance criteria their own IDs in .tellback/specs.toml.
Use the repo-relative component path and the exact runner ID from the evidence.

```toml
[[requirement]]
component = "orders"
id = "ORD-7"
kind = "Boundary"
text = "Only the buyer can cancel an order."

[[group]]
name = "Cancellation permissions"
component = "orders"
requirements = ["ORD-7"]
tags = ["buyer_only"]
cases = ["tests/orders.py::test_cancel_as_*"]
```

Any matching tag or case pattern links the observation. The reach adapter returns
a test ID, result, timings and optional tags as an array of strings. Python
includes pytest keywords. Other frameworks can export tags, traits or categories
through their own adapter. A missing observation can mean an unlinked case,
a missing test or a partial run. Split compound rules for condition-level results.

Run a local review with `python -m tellback review BASE --interactive`.
Use Run all review tests to repeat the configured comparison and any extra
reviewer file. Explore component health opens the project's health measurements.
Use the measurement action there to refresh those results. Ctrl+C stops the server.
