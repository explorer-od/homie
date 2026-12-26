---
id: 004
title: Run it all locally, with clear settings and safe secrets
status: approved
owner_approved: 2026-12-26
folders: [harness, tests, tools, .github, docs, specs, README.md, Dockerfile, .dockerignore, .gitignore, compose.yaml]
contracts: none
risk: Critical
---
# 004 · Run it all locally, with clear settings and safe secrets

## Why
The owner and any contributor must be able to try the whole house on one computer, and nobody's keys may end up in
the repo, a log or an image. Asked for by the owner on 26 December 2026.

## What will be true afterwards
- **R1** One documented command starts the server and the four stand-in patches in Docker from a fresh clone. Docker
  is the only thing to install. No cloud account or key is needed, and no internet once the images are built. Speech
  and AI are played by stand-ins.
- **R2** One documented command runs every check and journey in Docker on the same terms. The checks on GitHub use the
  same definition, so a result on a laptop and one on GitHub come from the same versions of everything.
- **R3** Every setting is declared once, with its type, its default and what it does. Values come from the defaults,
  then a settings file, then the environment. A test fails when a setting is missing from the settings page.
- **R4** An unknown, missing or wrong setting stops the start and names it, without printing its value.
- **R5** A secret is read from a file that the settings point to. On a laptop it is outside the repo and
  handed to the container read-only. In a cloud the provider's secret store supplies the file, and the server needs no code of that provider.
- **R6** A set-up command creates a missing main key, readable only by its owner, and never overwrites one.
- **R7** The server refuses to start when a secret file is missing, readable by others, too weak, an example value,
  inside the data folder or not the key the stored data was written with.
- **R8** No secret appears in a log, an error, the image or the repo. Git and Docker ignore local secret files, and
  a check refuses one that is committed anyway.
- **R9** The main key can be changed. If that stops halfway, every home still opens with the old key or the new one.
- **R10** The server image started locally is the one the cloud runs. Only settings and secrets differ. The image for
  checks is built from the same file, base and locked packages, and adds only the test tools.
- **R11** A test that calls a real provider runs only when someone asks for it, signs in as that person with no key
  file, sends invented words only, and reports "not run" when it can't run. It never counts as passed.
- **R12** The documented start command gives a home that works: the items it needs are switched on by a setting or a
  command, never by test code. The end-to-end journey starts the server with that same command.
- **R13** Each stand-in can speak English, Marathi or Hindi.

## Examples
| Given | When | Then |
|---|---|---|
| A fresh clone | The set-up and start commands are run | All four stand-ins connect, and "shampoo is over" reaches the fridge |
| A settings file with a misspelt name | The server starts | It stops and names the setting |
| A fresh home started as documented | "shampoo is over" from a stand-in | The list has shampoo |
| Stored data and a different main key | The server starts | It refuses before issuing a pairing code |
| A main key file anyone can read | The server starts | It refuses and says how to fix the permissions |
| A key change stopped halfway | The server starts again | Every home opens, and the change can be finished |
| No Google sign-in | The real-provider test is asked for | It reports "not run" |

## Not included
The Gemini adapter and its own tests, which come with the spec that adds it. Setting up Google Cloud. Signing
people in. Real speech quality, which needs recordings and a provider. Private items.

## Privacy and safety
Local runs use invented homes and words, and nothing leaves the computer. Losing the main key loses the data, so
the set-up command says to keep a copy somewhere else.

## Questions for the owner
1. Approve this split: everything runs locally with stand-ins by default, and real Gemini only when you ask, with
   your own Google sign-in?
2. Allow this change to edit `.gitignore` and the checks, which are protected?

## How we'll know
On a Mac and on Linux, each with only Docker and no cloud account, someone follows the README only: sets up, starts, adds an item from one
stand-in, sees it on another, restarts and finds it still there.
