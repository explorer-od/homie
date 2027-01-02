# Tasks for 006 · Permissions and the phone page

## T01 · Formats: how long a yes lasts, and grants
- **State:** review
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R4, R5, R7
- **Folder:** contracts
- **Needs:** nothing

## T02 · Admin, members and who owns a patch
- **State:** review
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** DOR-1 (from R1). It records who a caller is and decides nothing about what they may do
- **Folder:** harness/front_door
- **Needs:** T01

## T03 · The registry keeps the admin's choice for an outside tool
- **State:** review
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R11. Tied to the installed item's digest
- **Folder:** harness/registry
- **Needs:** T01

## T04 · The gate decides who may answer and accepts a current grant or choice
- **State:** review
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** GATE-4, GATE-6 (from R3, R4, R5, R6, R11)
- **Folder:** harness/gate
- **Needs:** T01, T03

## T05 · Grants are kept, stopped and jobs claimed
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** RUN-3 (from R3, R7, R8). The runner is given the verified caller by the server; it never imports the front door. Claiming has one atomic winner, invalidates stale prompts on other phones, and rechecks routing immediately before queued-answer delivery. Required tests: `two_claimants_one_winner`, `claim_with_queued_answer`, `stopped_grant_after_restart`, `same_alias_new_endpoint`
- **Folder:** harness/runner
- **Needs:** T02, T04

## T06 · Serve the page with the origin rules
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** ADP-2 (from R9). It serves files and reads tokens; it holds no rule about who may do what
- **Folder:** harness/adapters
- **Needs:** T01

## T07 · Wire the caller, the gate, the set-up question and the page
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** HAR-3 (from R2, R10, R11). Wiring only: the server holds no rule
- **Folder:** harness/app
- **Note:** decided by the owner on 2026-12-28: a personal patch with nobody on it is inaccessible until the admin
  assigns it. The wiring must show nothing private there.
- **Needs:** T05, T06

## T08 · The page's client
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** CLI-1, CLI-2 (from R10)
- **Folder:** app/client
- **Needs:** T07

## T09 · The screens and wording
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** PHN-1, PHN-2, PHN-3, SCR-1, SCR-2, SCR-3 (from R9): Marathi, Hindi and English, large text, a name for every control
- **Folder:** app/screens
- **Needs:** T08

## T10 · Trial and Docker journey
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TST-1
- **Folder:** tests
- **Needs:** T09
