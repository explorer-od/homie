# Order of work for 012 · Tellback

**State:** an outline to read beside the [draft spec](spec.md). Exact files and tests follow when the spec is approved.

**You can use the first version today.** It is a trial in Python, kept outside this repo. One command draws the map or the review
page, and one small file changes how they look. It is the model for the real program and is never merged.

| Pull request | What you get | Folders | Needs |
|---|---|---|---|
| **T01** Method and skill file | AI writes the next change with six fields and sources. No program needed | `tellback` `.claude` `AGENTS.md` | Spec approved |
| **T02** Cases | Small example projects as text, with the map and page each must give. This is how you judge the program | `tellback` | T01 |
| **T03** Decision: Rust for this folder | A one-page record to approve | `docs` | - |
| **T04** Homie's checks learn Rust | Formatting, tests, coverage, planted bugs and package names for `tellback/` | `tools` | T03 |
| **T05** One more CI job | It ends at once when nothing of Tellback's changed, so Homie's checks stay as fast | `.github` | T04 |
| **T06** `tellback map`, any language | Folders, documents, rules, the panel, the summary and the look file. A made-up language in the tests keeps the core free of any real one | `tellback` `.tellback` | T02, T05 |
| **T07** Python's reader | Names, links and tests on the map, through the same way in | `tellback` | T06 |
| **T08** `tellback check` | Gaps, overrides, six fields, sources, and the project's own types, words and icons | `tellback` `.tellback` | T07 |
| **T09** `tellback review` | The review page, with the project's own tests run | `tellback` | T08 |
| **T10** A download for Mac and Linux | Nobody has to install Rust | `tellback` `.github` | T09 |
| **T11** Homie uses it | The commit hook and CI, at one fixed version | `tools` | T10 |

`tools/` and `.github/` can't change together with product code, so T04, T05 and T11 stay separate. T10 is split in two for the
same reason.

## What was measured
On a cloud machine with four cores, on 27 December 2026. "Large" is Home Assistant: 32,029 files, 21,352 of them Python.

| | First version, Python | Goal | Rust, reading only |
|---|---|---|---|
| Homie, the whole check | 0.8 to 1.1 s | Under 1 s | 0.08 s |
| Homie, page for pull request 67, without tests | 2.8 s | Opens before the tests end | - |
| Large, the whole map | 174 s and 5.2 GB | Under 10 s for 10,000 files | 7 to 9 s and 0.2 GB for 21,352 files |
| Large, boxes on one screen | 1,656 | About 30 | - |
| Large, page for a change of 413 files | Stopped, unfinished after 9 minutes | Opens before the tests end | - |

The Rust numbers are for reading with tree-sitter and finding names, imports and tests. Reading took the first version 61 of its
174 seconds. The rest is how the first version searches and what it keeps, so Rust alone isn't enough. Huge
changes don't work yet at all: the page builds both whole maps to compare them. With the first step below it needs only the changed files.

1. Keep a small record per file, not everything read from it, and reuse it while the file's content is the same. The records sit in
   `.git/tellback/`, which is never committed. A hook then reads only changed files.
2. List the words in all tests once. Searching for each name took 75 seconds.
3. Fold areas until about 30 boxes are left, and load details when a box is opened.

## Choices
**What reads the code.** Both are MIT licensed and were tried on the 21,352 files:

| | Time | Files it couldn't fully read | Other languages | Risk |
|---|---|---|---|---|
| tree-sitter | 7 to 9 s | 17 | Many, each with a published grammar | Stable |
| Ruff's own parser | 1 s | 0 | None | Published for others only by a third party, and it changes often |

Take tree-sitter. It is slower, but one small text file per language is enough, and it stays inside the goal. The patterns were also
tried on 2,301 TypeScript files: five lines, 0.4 seconds. A project that needs the 17 files gets a gap that names them.

**No reader yet.** The first version already draws a TypeScript repo of 332 folders in 0.8 seconds, with no names, links or tests.

**Which tests run.** With a reader, those that reach a changed file through imports: 59 of 111 test files for pull request 67. When a file changes
that no import explains, such as a setting or a schema, all of them run. A test that ran on exactly the same code, packages and
settings isn't run again, and the page says so. *(The reuse is not tried.)*

**Results on the page.** The page is a file, with no server. It opens at once and looks again at a small results file beside it while
the tests run. If a browser refuses that, the page opens when the tests end. *(Not tried. T09 settles it.)*

**Tests that need more.** Tests start with the project's own command. When a package or Docker is missing, the page says "not run" and
what is missing. The program installs and starts nothing itself. A project's own command may: `uv run` fetches that
project's packages.

**A stranger's change.** Drawing it only reads files. Its tests are code that would run on your computer, so they stay off until you add
`--trust`. A change from a branch of the repo itself runs without asking.

**Getting the program.** A small script downloads one fixed version, compares it with the checksum kept in the repo, and stops if they
differ. The same script runs on a Mac and in CI.

## What could go wrong
- **A page that looks right and isn't.** The cases hold planted faults, and each must be caught.
- **Too many questions.** On 53 merged pull requests the first version asked 46 in total, and 38 got none. If it grows, drop questions, don't mute them.
- **People stop reading.** The page must fit about a minute. It suggests splitting a change that touches more than ten parts.
- **Going back.** Homie doesn't need Tellback to run. Removing the hook, the job and two folders undoes it.
