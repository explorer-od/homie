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

`reader` and `parts` read the checkout. `record` plays the tests and writes what happens as lines, so that another language can have its own recorder. `tags` reads the tags, `happened` watches the tests that have one, `facts` looks for the six kinds in that, and `claimed` and `shown` put it next to the rules. `way`, `source`, `values`, `data`, `proof`, `logs` and `story` turn a recording into steps. `live` and `serve` keep the page up to date.

## Must never

- Change what a test checks, or how it ends
- Run a command that comes from the page
- Keep a recording in the project
