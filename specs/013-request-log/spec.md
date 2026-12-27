---
id: 013
title: Follow any request in the log, from arrival to answer
status: approved
owner_approved: 2026-12-27
folders: [harness/app, harness/ports, harness/adapters, harness/runner, tests/standins, tools/boundaries.json, docs]
contracts: none
risk: Critical
---
# 013 · Follow any request in the log, from arrival to answer

## Why
"Shampoo is over" was said, and nothing is on the list. Today nobody can find out why: no part writes a log line for such a
request, not even when Homie crashes. The person who runs a home's server should be able to see what it did, and why.
This builds the "Diagnostics" row of [How we work](../../docs/HOW-WE-WORK.md#technical-stack).

## What will be true afterwards
- **R1** Every request writes one line at each step: it arrived, what was understood, what the gate decided and why, how the
  ability ended and whether anything was saved, the answer, and whether the answer went out or was lost.
- **R2** Every refusal, time-out and crash writes a line that says why. A crash names the error and the line of code. A caller
  turned away at the door, and a message that can't be read, write a line too.
- **R3** All lines of one request share a trace, and so do the lines of a repeat of it. Two requests never share one.
- **R4** A line has only the events and fields of one list in the code, and each field takes a number, an id of a fixed shape or
  a word from a fixed list. Anything else is written as `?`. So no line can hold what was said, what is on a list, a home's or
  a patch's name, an address, a key or a code.
- **R5** Homie never waits for its log. If the file can't be written, the request goes on, the line goes to the server's own
  output, and the next line that can be written is preceded by one that says how many are missing.
- **R6** The log is one file a day in Homie's own data folder, readable by its owner only. Each is kept for 14 days and holds
  at most 10 MB. A day that is full says so once. Nothing is sent anywhere.
- **R7** `python -m harness.app --log problems` shows what went wrong in the last 24 hours, `--log all` everything in them, and
  `--log tr-…` one request from start to end. It changes nothing.
- **R8** The lines about jobs of the AI engine, printed today as text, join this log with the trace of their request.

## The lines
Each is one JSON object: `time` (UTC), `level`, `trace`, `event`, then the event's own fields.

| Event | Fields | Level |
|---|---|---|
| `request.arrived` | `patch` (a random id), `kind`, `language`, `chars` | info |
| `request.understood` | `result`, `item`, `ability` | info |
| `request.refused` | `reason`: too long, only approves, stopping | warn |
| `gate.decided` | `verdict`, `reason`, `item`, `ability` | info, warn for a no |
| `ability.ended` | `item`, `ability`, `status`, `reason`, `error`, `saved` (yes, no, unknown), `repeat`, `ms` | by status |
| `request.crashed` | `error`, `place` | error |
| `request.answered` | `status`, `ms` since it arrived | by status |
| `answer.sent`, `answer.lost` | `error` | info, warn |
| `door.refused` | `step`, `reason`, `error` | warn, error if keys can't be read |
| `message.failed` | `patch`, `error` | warn |
| `server.started`, `server.stopping` | | info |
| `log.lost`, `log.full` | `lines` | error |

Info is as it should be, warn is "not done, and on purpose", error is "something is broken". There is no setting for it.

## Examples

| Given | When | Then |
|---|---|---|
| The lists skill is on | "Shampoo is over" | Six lines, one trace, `saved=yes` |
| The answer was cut off, so the patch sends the same request again | It arrives twice | Same trace. The second says `saved=no repeat=True` |
| Something private is asked at a shared patch | The gate says no | `gate.decided verdict=no reason=private_to_phone` |
| The disk is full | "Shampoo is over" | `ability.ended status=failed error=StorageFullError saved=no`, and the patch still gets its answer |
| The disk has no room for the log either | Any request | The answer is as before. The line is in the server's output, and later `log.lost lines=…` |
| A skill's code breaks | Any request | `request.crashed` with the error's name and place, never its text |
| Two homes ask at the same time | Their lines are mixed | Each trace holds one home's request only |

## Not included
- **Alerts and a health page.** They would need a person to choose what is worth a message, and a way to reach them. This log
  gives them what they need: levels, fixed event names, and a trace to open.
- **Sending logs elsewhere.** It would leave the home, so it needs a yes of its own.
- **What changed on a list.** That stays in the home's own encrypted record of changes, written together with the change. This
  log is for finding faults, and a power cut may lose its last lines.

## Privacy and safety
The log is not encrypted, so that it can be read when the store is broken. It shows when a patch was used and which skill ran,
never for which home or person. A skill's id can say something about a home, so a skill's maker should not put a name in it.
Erasing a home does not take out its lines: they hold only random ids, and are gone after 14 days. The trace is the start
of the request's receipt, which is a one-way code.

## Questions for the owner
Approving this spec also says yes to these.

1. 14 days and 10 MB a day, about 10,000 requests.
2. A new rule in each of `harness/app`, `harness/ports` and `harness/adapters`, so that a later part can't leave its lines out.

## How we'll know
In Docker, with two homes set up differently: the examples above, a really full disk, and a marker word planted in every request,
name and key that is in no file and no output. A person finds out why a request failed with two commands.
