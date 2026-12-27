---
id: 012
title: Tellback, a map of the code that writes itself
status: draft
owner_approved: 
folders: [tellback, .tellback, .claude, tools, .github, docs, specs, AGENTS.md]
contracts: none in Homie. Tellback has its own format, tellback/1
risk: Critical
---
# 012 · Tellback, a map of the code that writes itself

Every line says where it comes from: **you** (the owner's words, quoted), **code** or **rule** (it can be looked up), or
**assumed** (an agent chose it, so check it first). The method is in [method.md](method.md) and the order of work in
[plan.md](plan.md).

## Why
AI writes most of the code. The owner wants one picture of it, "auto generated based on the code", to know at any time what it
does, what a pull request changed, and whether that is what they asked for.

## What will be true afterwards
- **R1** One command draws the whole codebase from the code alone, with no AI. The first screen has a flat map, a panel
  to every other view and a short summary. *(you: "showing a summary of what the code does")*
- **R2** All of it comes from one written format that fits any repo. Each language has a small reader that plugs in, and Python's
  comes first, with no shortcut. The core names neither Python nor Homie. *(you: "a defined format metadata", "start with
  python", "work across all languages")*
- **R3** `tellback review 67` opens a page on this computer and runs the affected tests with the project's own command. The page
  shows what was asked beside what happens now, assumptions with the riskiest first, what nobody asked for, warnings and
  results. *(you: "verify what happened was it as they intended", "automatic". Reading results from a JUnit file is assumed)*
- **R4** A person may write one plain message. AI fills in six fields: want, examples, failure, touches, must not change,
  proof. Code can't pass while one is empty, and every line has a source. *(you: "mandatory to have all info", "the six")*
- **R5** A gap fails until the repo overrides it with a reason. Then it passes and shows as a warning. A map that disagrees
  with the code can't be overridden. *(you: "gaps but list them as warnings". The second half is assumed)*
- **R6** Nothing generated is saved in the repo. The check builds the map twice, and refuses a difference or a name, link
  or test that isn't there. *(you: "save nothing", "keep it verifiable through program, lintable")*
- **R7** The commit hook and CI run the same program. Each message says what is wrong, where, and how to fix it. A skill
  file teaches any AI the method. *(you: "we can also add precommit hook")*
- **R8** A project can change its types, words, icons and the whole look in small files. It can't switch off the six fields,
  the sources or the core checks, or hide a warning, an assumption or a failed test. *(you: "types, vocab, icons",
  "customisable so people can tweak it easily as they want on how it looks". The limit is assumed)*
- **R9** The hook takes under 1 second, a map of 10,000 files under 10, and a page shows about 30 boxes at once. Bigger
  areas and long changes are folded, riskiest first. *(you: "huge diagrams , huge diffs". The numbers are assumed)*
- **R10** A person approves every merge and can change anything before it. They may delegate that, with a scope and an end date.
  *(you: "delegate this approval to ai". Scope and end: rule, HOW-WE-WORK.md)*

## Examples
| | Given | When | Then |
|---|---|---|---|
| Works | "The kitchen should also tell me how it ended", built by AI | `tellback review 67` | The wish, the new behaviour and its passing test stand side by side |
| Works | A TypeScript repo, which has no reader yet | `tellback map` | Folders and documents are drawn. It says that names and links can't be seen |
| Refused | A change with "Failure" left empty | It is committed | The hook names the file and the empty field |
| Refused | An AI quotes words the owner never wrote in the request | CI runs | The line fails: "these words aren't in the request" |
| Breaks | The tests need a package or Docker that isn't there | The page opens | It says "not run" and why. It never looks passed |

## Failure
- If nothing shows who uses a changed file, or its language has no reader, every test runs, and the page says why. *(you:
  "support any language". code: the first version does the first half)*
- A change from outside the repo is drawn, but its code isn't run until a person has read it and says so. *(assumed)*
- A file that can't be fully read is listed as a gap, and the rest is still drawn. *(assumed)*
- A downloaded program that doesn't match the checksum kept in the repo isn't run. *(assumed)*

## Touches
- **Homie's checks:** `tools/` refuses Rust files today, and doesn't read Rust's package files. *(code: boundaries.py, guard.py)*
- **CI:** one more job, which ends at once when nothing of Tellback's changed. *(assumed)*
- **Packages:** tree-sitter, which reads code in many languages, and its Python grammar. None in Homie itself. *(assumed)*
- **Data:** it reads the checkout and runs the project's own tests with the person's rights. It sends nothing. *(assumed)*

## Must not change
Homie stays in Python and runs without Tellback. No existing check gets weaker. Approved specs stay frozen, and only the
owner approves them. The 3D walkthrough stays paused. *(rule: SPC-1. you: "rust is just the tool which powers ci and precommit")*

## Not included
Readers for languages other than Python, 3D, hosting, comments on GitHub, any AI inside the program, and a repo of its own.

## Privacy and safety
Icons and text from a project are shown as pictures and plain text, never run. The page stays on this computer. Quotes of a
person's request go in the repo, so they must hold nothing private.

## Questions for the owner
Approving this spec also says yes to these. Change any of them before approving.

1. **Its own folder, `tellback/`,** not inside `tools/`. It is easier to move out later, and `tools/` only holds the version Homie uses.
2. **Rust for that folder only.** Decision 0011 names Python for tools, so a short record comes first. You don't read Rust, so
   you judge it by small example projects and the map each one must give.
3. **An exception to constitution rule 15,** which wants two real uses before a new layer. Today Homie is the only project, and
   Python the only language.
4. **Each task's six fields go in `specs/NNN-name/changes/TNN.md`.** Your feedback changes that file, then the code. The
   approved spec stays frozen, and feedback that goes against it needs a new yes.

## How we'll know
It is proven, and can move out, when all of these hold:
- You have judged ten Homie pull requests in a row from its page alone, and nothing important was missing.
- In those ten it never stopped a correct change, and it catches every planted fault in its list.
- It draws two Python projects that aren't yours with no change to the program, and R9's times are met on one of 10,000 files.
- A repo in another language, with no reader, still gets its folder map, six fields, review page and test results. A made-up
  language, used only in the tests, plugs in without a change to the core.
