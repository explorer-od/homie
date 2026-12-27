# Tasks for 013 · Follow any request in the log, from arrival to answer

One builder, in order.

## T01 · A request that a known phrase answers, and its refusals and crashes
- **State:** review
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** HAR-3, REC-5, PRT-1, ADP-1 (from R1 to R7)
- **Folder:** harness/app
- **Needs:** nothing

## T02 · The engine's jobs in the same log
- **State:** planned
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** RUN-3 (from R8)
- **Folder:** harness/runner
- **Needs:** T01

## T03 · A new part can't leave its lines out
- **State:** planned
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** a new one in each of harness/app, harness/ports and harness/adapters (question 2)
- **Folder:** harness/app
- **Needs:** T02
