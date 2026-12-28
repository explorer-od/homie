# Tasks for 005 · The engine, end to end

One builder, in order. All eight are built and opened as pull requests; an independent review asked for changes, which are being made.

Evidence, 26 December 2026:
- `./check all` passes for each task on this Mac, and in Docker without internet for T08.
- A real trial with the owner's Google sign-in and invented words: two things added and undone; a shop question
  approved on the pretend phone; the server restarted while a question waited; Marathi and Hindi requests.
- Not run: the deliberate-bug check on the new code, a journey test with the engine under tests/journeys (the folder may not import the server, so changing that needs the owner; an offline journey is in harness/app/test_engine_journey.py, with the shop in memory), and
  an independent review.

The two new packages are a change of their own (branch `005/T09-packages`), because package files may not change
with product code.

## T01 · Formats: ability facts, waiting answers, approvals
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #58 (2cc1e33, 2026-12-27)
- **Rule:** from R5, R7
- **Folder:** contracts

## T02 · Engine and tool ports with fakes
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #59 (aedf2ff, 2026-12-27)
- **Rule:** from R3, R4, R13
- **Folder:** harness/ports

## T03 · One permission rule from ability facts
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #60 (f5fc409, 2026-12-27)
- **Rule:** from R5, R6
- **Folder:** harness/gate

## T04 · Saved jobs, guarded steps, approval, undo and limits
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #61 (4a02592, 2026-12-27)
- **Rule:** from R1-R4, R7, R9-R12
- **Folder:** harness/runner

## T05 · Settings, approver phone and wiring
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #62 (f42f410, 2026-12-27)
- **Rule:** from R8, R13-R15
- **Folder:** harness/app

## T06 · MCP connection and a pretend shop
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #64 (f5cebaa, 2026-12-27)
- **Rule:** from R4, R11
- **Folder:** harness/adapters

## T07 · ADK engine adapter
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #65 (d7d5edc, 2026-12-27)
- **Rule:** from R3, R4, R12, R13
- **Folder:** harness/adapters

## T08 · Trial command, Docker and journey
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #66 (0745574, 2026-12-27)
- **Rule:** from R14
- **Folder:** tests

## T09 · Add the two packages
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #63 (61efeb6, 2026-12-27)
- **Rule:** from R3
- **Folder:** pyproject.toml, uv.lock

## T10 · The answer also reaches the patch that asked
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #67 (2c885ce, 2026-12-27)
- **Rule:** HAR-3, PAT-2
- **Folder:** harness/app, tests

## T11 · Read the list before adding to it
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #68 (cf007ba, 2026-12-27)
- **Rule:** ADP-1 (best effort: it is an instruction to the model)
- **Folder:** items/skills, harness/app, harness/adapters

## T13 · A burst cannot go over the job's or the day's limit
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #70 (c76fa9d, 2026-12-27)
- **Rule:** RUN-2. The owner chose a spending cap after review of the runner.
- **Folder:** harness
