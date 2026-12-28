# Tasks for 013 · Follow any request in the log, from arrival to answer

One builder, in order.

## T01 · A request that a known phrase answers, and its refusals and crashes
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #76 (a66aadf, 2026-12-28)
- **Rule:** HAR-3, REC-5, PRT-1, ADP-1 (from R1 to R7)
- **Folder:** harness/app
- **Needs:** nothing

## T02 · The engine's jobs in the same log
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #77 (7f3bde4, 2026-12-28)
- **Rule:** RUN-3 (from R8)
- **Folder:** harness/runner
- **Needs:** T01

## T03 · A new part can't leave its lines out
- **State:** merged
- **Holder:** builder
- **Owner question:** The tests are built under rules that exist. Homie's checks can't take in a new rule number for a folder that has code: the map and the test may not change together, each fails without the other, and the list of waiting rules may only shrink. Leave the tests under HAR-3, DOR-5, REC-5, PRT-1, PRT-2 and ADP-2, or change the check first?
- **Blocker:**
- **Merge receipt:** #78 (80902e7, 2026-12-28)
- **Rule:** meant as a new one in each of harness/app, harness/ports and harness/adapters (question 2)
- **Folder:** harness/app
- **Needs:** T02
