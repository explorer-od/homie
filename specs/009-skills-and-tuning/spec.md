---
id: 009
title: Turn skills on and off, and let Homie only suggest changes
status: approved
owner_approved: 2026-12-26
folders: [contracts, harness, items, tests, docs, specs, README.md]
contracts: none
risk: Core
---
# 009 · Turn skills on and off, and let Homie only suggest changes

## Why
"Try it without the shop for a week." Skills are switched on from the command line today. Builds on 006 and 007.

## What will be true afterwards
- **R1** There is one agent. What it can do is the set of skills switched on for that patch.
- **R2** The admin switches skills on and off on the phone page. Switching on shows the four facts of each ability and
  asks for a yes.
- **R3** A skill switched off is not offered to the model and never runs, including for a job already started.
- **R4** Each change of skills, model or limits gets a settings version, and every job records it.
- **R5** Homie may suggest a change to the model or a limit, with the numbers behind it. Nothing changes until the
  admin taps yes.
- **R6** The admin can return to an earlier settings version.
- **R7** A suggestion is worked out from the log's counts, never from anyone's words, and never offers a choice the
  admin has not set up.

## Examples
| Given | When | Then |
|---|---|---|
| The shop is switched off | "What does soap cost?" | Homie says it can't, and nothing leaves |
| A cheaper model is set up and jobs are small | A week passes | The page suggests it; nothing changes until a yes |
| The admin goes back a version | The next job starts | It uses the earlier settings |

## Not included
Homie changing its own instructions, installing skills from the internet, and several agents.

## Privacy and safety
Suggestions use counts, times and costs only. No new data leaves the home.

## Questions for the owner
Approving this spec also says yes to these.

1. Suggestions are made at most once a week.

## How we'll know
In Docker: switch the shop off and on from the page, see that a waiting job can't use a switched-off skill, and
accept and undo one suggestion.
