---
id: 002
title: First working slice of the server
status: approved
owner_approved: 2026-12-25
folders: [tools, pyproject.toml, uv.lock, contracts, harness, items, tests, docs, specs, README.md, Dockerfile, .dockerignore]
contracts: adds homie.pair/1, homie.hello/1, homie.request/1, homie.answer/1, homie.item/1
risk: Critical
---
# 002 · First working slice of the server

## Why
Someone in the shower notices the shampoo is over. The server should put it on the home's list, and we should
be able to try that today, before any board is built.

## What will be true afterwards
- **R1** One command starts the server on a laptop, and the same code runs in one container. A wrong setting stops the start and names it.
- **R2** A patch is paired with a code that works once and runs out. It then has its own key.
- **R3** The key alone decides the home. One home never reads, changes or detects another's data.
- **R4** "Shampoo is over", in English, Marathi or Hindi, adds it to the home's list, and the answer names it. Nothing is added twice.
- **R5** "Undo" within ten minutes removes exactly that addition, unless someone changed it since.
- **R6** A request always ends with one answer. If saving fails, the answer says it was not added.
- **R7** The answer fits the patch's working parts: shown on a screen, spoken by a speaker, a signal from a light.
- **R8** Anything not listed as allowed is refused.
- **R9** Each home's data is in its own encrypted file, and its key is not stored beside it.
- **R10** A stand-in for each of the four patches runs on a laptop, speaks the same messages a board will, and can lose a part or its connection.
- **R11** The core is generic. It names no use, item, household, device or vendor. The list works only through its item:
  without it the server still starts and answers "I can't do that yet", and a second item needs no core change.
- **R12** Every test of behaviour that touches a home runs with at least two homes set up differently (language,
  patches, items switched on), with their requests mixed. The homes, settings and registry entries are test data.
- **R13** All server code and formats have every line and branch run by a test. Every pairing of the four stand-ins
  with each language, and with each part missing, is covered.

## Examples
| Given | When | Then |
|---|---|---|
| A paired bathroom stand-in | "शॅम्पू संपला" | शॅम्पू is on the list, and the answer says so in Marathi |
| Shampoo added a minute ago | "Undo" | It is gone, other entries stay |
| The disk is full | "Shampoo is over" | "I couldn't save that" |
| A pairing code used once | It is used again | Refused |
| Two homes | One adds shampoo | The other's list is unchanged |
| A patch with only a light | Anything is added | The light signals it was done |

## Not included
Real speech (stand-ins send typed words), any AI model, the phone app, timers and reminders, extensions that run
their own programs, private items, board firmware, and anything on Google Cloud.

## Privacy and safety
Only invented homes and words. Nothing leaves the computer it runs on. Logs hold no words that were said.
A stand-in sends words only while its talk control is "held".

## Questions for the owner
Approving this spec also says yes to these. Change any of them before approving.

1. Accept decisions 0005, 0007, 0010, 0011 and 0012: SQLite, one encrypted file per home, one container, Python, and skills as steps.
2. Add three packages: `aiohttp` (web server and patch connection), `pydantic` (message formats) and
   `sqlcipher3` (encrypted files, licence to be confirmed before it is added).
3. Add one folder, `tests/standins`, for the stand-in patches.

## How we'll know
You start the server, start the bathroom stand-in, type "shampoo is over", and see it on the fridge stand-in.
