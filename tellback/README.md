# tellback

Shows what a codebase does, from its code, its tests and what they really do. This is a prototype, for feedback.

| | |
|---|---|
| Name | Tellback |
| Without it | You would have to read the code to learn what happens to one request. |

## Try it

From the project's own folder:

```
uv run python -m tellback open
```

It opens a page on this computer and on no other. Press **Run it**: that plays the scenario's real tests with the code in this folder, and shows step by step what each part got, checked and passed on. When a file changes, it reads the code again and plays the tests that used that file. It asks again after a pull or a change of branch, because then the code may be somebody else's.

`export FILE.html` saves a copy that opens without this program. `check` plays every scenario and fails when something doesn't fit. `health` runs all tests, breaks each part on purpose in a copy of the project, and says which questions are proven: it takes a while the first time, and afterwards it only breaks what changed.

## What a person writes

Only what a program can't know. Everything else is read from the code or seen in a run.

- **A test file** says who wants what: `Scenario`, `Who`, `Where`, `Starts` and `Wish`, one to a line, in its first text.
- **A test** has a title in plain words, a `Kind` and how it `Ends`. Names in braces are filled in from the run.
- **A part's own document** has a `Name` and says what happens `Without it`, in its table.
- **A named file inside a part** begins its first text with the name and a colon, like `Desk: passes requests …`.
- **A check** in the code can have its meaning in a comment above it, beside it, or first under it.
- **`.tellback/says.toml`** holds the same words for code that should stay as it is: a file's name and job, what a function does, and why a check is there. A line whose code is gone is a problem.

## What it checks

`check` fails when a test fails, when a label doesn't fit the code or the run, when an answer doesn't agree with what is really kept, when nothing shows that anything is really kept, and when the page holds a value that its own run never saw. It warns when something is saved or fails and no line of the program's own log tells of it, and when a log line holds a private value. `[logs]` in `.tellback/types.toml` says what must be logged and which fields are private.

The project's own lists are in [.tellback](../.tellback): the areas, the kinds and how values are said, the drawings, the look, and the command that plays a language's tests.

A result counts only as long as every file that its run used is the same. A run with a stand-in in the place of something real says so.

## Health

Each part answers the questions that its kind of work asks for: wrong input, not allowed, something breaks, too slow, trying again, and more, in `tellback/questions.toml`. A question is proven when every place in the code that deals with it was reached by a test, and that test failed when the place was broken. It is a count with the open ones named, never a grade. A project adds or changes questions in `.tellback/questions.toml`, and a person can write in `.tellback/skips.toml` why one doesn't apply.

## How it works

`reader` and `parts` read the checkout. `record` plays the tests and writes what happens as lines, so that another language can have its own recorder. `way`, `source`, `values`, `data`, `proof`, `logs` and `story` turn a recording into steps. `live` and `serve` keep the page up to date.

## Must never

- Change what a test checks, or how it ends
- Run a command that comes from the page
- Keep a recording in the project
