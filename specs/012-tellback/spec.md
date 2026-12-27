---
id: 012
title: Tellback, a map of the code that writes itself
status: approved
owner_approved: 2026-12-27
folders: [tellback, .tellback, .claude, tools, .github, docs, specs, AGENTS.md, CONSTITUTION.md, harness/app/scenarios, pyproject.toml]
contracts: none in Homie. Tellback has its own format, tellback/1
risk: Critical
---
# 012 · Tellback, a map of the code that writes itself

Every line says where it comes from: **asked** (the owner asked for it), **review** (from the owner's own review of the trial),
**code** or **rule** (it can be looked up), or **assumed** (an agent chose it, so check it first). The method is in
[method.md](method.md), and the order of work and what was measured in [plan.md](plan.md).

A trial in Python has shown most of the map and the evidence. What it has not shown is marked *not tried*.

## Why
AI writes most of the code. The owner wants one picture of it, made by a program, to know at any time what the software does,
what a pull request changed, and whether that is what they asked for.

## One format, three layers
Each layer can run without the next, and all three write `tellback/1`. *(review)*

| Layer | Answers | Runs | Time |
|---|---|---|---|
| **1. Structure and intent** | What exists, what was asked, what is missing | At every commit and in CI | Under 1 second on Homie |
| **2. Runs** | What really happened, step by step | For the live page and the review page | Seconds |
| **3. Health** | Would a test notice if this broke? | For the review page, on what changed | Seconds to minutes |

## What will be true afterwards
- **R1** One command opens the whole codebase in a browser on the person's own computer: a flat map, a panel to every other
  view, and a short summary. No AI is needed to make it. *(asked)*
- **R2** A scenario can be played step by step from the person to the answer, with the data that passes, its contract, the log
  lines and the test that ran. It also shows other ways it can go: refused, broken, too slow, said twice. *(asked)*
- **R3** Only the real picture, everywhere. Every value comes from a test that really ran on this code, and a program looks each one
  up in its run. An old run is marked as old. A scenario uses no stand-in for a real part. Where something real is missing, like a
  log line or a scenario for a part, the page says that it is missing and puts nothing in its place. *(asked)*
- **R4** The page opens on the first thing that doesn't agree: what was asked, what was answered, and what is really there
  afterwards. The last one is read from the store itself, never from a log line. *(review)*
- **R5** Each part shows every test that reaches it, by level, and how it copes with errors, retries, waiting, limits and private
  data. Its health is a count of answered questions, with the open ones named. It is never a percentage. *(asked. The count is assumed)*
- **R6** **Tested** and **proven** are two different words. Proven means that breaking the code on purpose made a test fail, and that
  this test puts nothing in the place of a real part. *(review and asked)*
- **R7** `tellback review` plays the same tests on the old and the new code, and shows what goes another way. Beside it stands
  what was asked, with every assumption in view. *(asked)*
- **R8** A person may write one plain message, and AI may draft the six fields from it: want, examples, failure, touches, must not
  change, proof. Code can't pass while one is empty, and every line has a source. Whatever was written down, by a person or an AI, is
  shown as not confirmed until a person approves, and never as what happened. *(asked)*
- **R9** A gap fails until the repo overrides it with a reason. Then it passes and shows as a warning. A map that disagrees
  with the code can't be overridden. *(asked. The second half is assumed)*
- **R10** Nothing generated is saved in the repo. *(asked)*
- **R11** The commit hook and CI run the same program. Each message says what is wrong, where, and how to fix it. A skill
  file teaches any AI the method. *(asked. Not tried)*
- **R12** The core names neither Python nor Homie. Each language has a reader that plugs in, and Python's comes first. *(asked)*
- **R13** A project can change its types, words, icons and the whole look in small files. It can't switch off the six fields or
  the core checks, or hide a warning, an assumption, a failed test or a fault that no test noticed. *(asked. The limit is assumed)*
- **R14** A repo with no notes for Tellback still gets a map, and the page says what it couldn't know. *(review)*
- **R15** Tellback asks for no change to a project's code. It reads comments where they exist, and does without them where they
  don't. Notes go in documents, in `.tellback/` and on tests. The code never asks whether it is being watched. *(review)*
- **R16** A secret is written as `[redacted]`, with no part of it left. An export that still holds what looks like a key isn't written.
  *(review)*
- **R17** A page shows about 30 boxes at once and folds the rest, riskiest first. A Critical folder, or a change to
  permissions, storage, sign-in or privacy, is never folded away. *(asked and review. Not tried)*
- **R18** A person approves every merge and can change anything before it. They may delegate that, with a scope and an end date.
  *(asked. Scope and end: rule, HOW-WE-WORK.md)*

## Examples
| | Given | When | Then |
|---|---|---|---|
| Works | "Shampoo is over", said in the bathroom | A person presses Play | Each step shows what came in, what was decided, what was saved and which log line was written |
| Works | A change that makes Homie say it isn't sure | `tellback review` | The one answer that changed stands beside the old one. The routes that stayed the same are counted |
| Works | A repo in a language with no reader yet | The map opens | Folders and documents are drawn. It says that names and links can't be seen |
| Refused | A change with "Failure" left empty | It is committed | The hook names the file and the empty field |
| Refused | An AI quotes words that aren't in the request | CI runs | The line fails: "these words aren't in the request" |
| Refused | A run holds a paired device's key | The page is made | It says `[redacted]` |
| Breaks | Saving is switched off, and Homie still says "Added" | The page opens | It opens on that, in red |
| Breaks | Homie writes no log line on a route | The route opens | It says "No log exists", and shows no line of its own |
| Breaks | The tests need a package that isn't there | The page opens | It says "not run" and why. It never looks passed |

## Failure
- What can't be played without a stand-in has no scenario, and the page lists the files that no scenario goes through. *(asked)*
- CI always runs every test. On a person's computer every test runs too when a setting, a contract or a port changes, or when
  nothing shows who uses a changed file. The page says which tests ran. *(review)*
- A change from outside the repo is drawn, but its code isn't run until a person has read it and says so. *(assumed)*
- A file that can't be fully read is listed as a gap, and the rest is still drawn. *(assumed)*
- When the code changes during a run, the result is thrown away. *(code: the trial)*

## Touches
- **Homie's checks:** `tools/boundaries.json` learns the folder `tellback`, and that nothing in Homie may use it. *(review)*
- **CI:** one more job, which ends at once when nothing it reads has changed. *(assumed)*
- **Packages:** none beyond those Homie already has. *(code: the trial)*
- **Data:** it reads the checkout and runs the project's own tests with the person's rights. Recordings stay in the person's
  cache folder. It sends nothing. *(assumed)*

## Must not change
Homie runs without Tellback. No existing check gets weaker. Approved specs stay frozen, and only the owner approves them. The
3D walkthrough stays paused. *(rule: SPC-1)*

## Not included
A version in Rust, trying it on other people's projects, readers for other languages, 3D, hosting, comments on GitHub, any AI
inside the program, and a repo of its own. The first two are postponed by the owner.

**On the roadmap, not in this spec:** *(asked, for later)*
- More kinds of checks beside health, chosen by what matters to the person who uses it. Each project can choose, change and add its
  own. Results of other tools in the common SARIF format, and tests that try many made-up inputs, belong here.
- A list of break attempts for the independent reviewer, picked by what a change touches: reading input, storage, homes, sign-in.
- One run followed across programs and containers, when the project itself passes a trace on.
- An AI skill that proposes the first notes for a repo without any. They stay proposals, marked as such, until a person takes them.
- The text of a pull request made from the six fields.

## Privacy and safety
Icons and text from a project are shown as pictures and plain text, never run. The page is served to this computer only. The
words of a person's request go in the repo, so they must hold nothing private.

## Questions for the owner
Approving this spec also says yes to these. Change any of them before approving.

1. **Its own folder, `tellback/`, in Python.** You can read it, Homie's checks already cover Python, and it is easy to move out later.
2. **An exception to constitution rule 15,** which wants two real uses before a new layer. The proposed words are in
   [plan.md](plan.md). They end after ten pull requests or 90 days, whichever comes first.
3. **Each task's six fields go in `specs/NNN-name/changes/TNN.md`.** Your feedback changes that file, then the code. The
   approved spec stays frozen, and feedback that goes against it needs a new yes.

## How we'll know
- You have reviewed ten Homie pull requests in a row with its page beside an independent review, and nothing important was hidden.
- In those ten it caught every planted fault in its list, showed no secret, and never stopped a correct change.
- Before it moves to a repo of its own, it also draws two Python projects that aren't yours, with no change to them. That part
  waits until you want it.
