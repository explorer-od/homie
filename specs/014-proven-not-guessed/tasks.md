# Tasks for 014 · Tested and proven, with nothing guessed from names

The pull requests of [the plan](plan.md), in its order. Which requirement each one serves was read from the plan and the
spec after the fact.

## T01 · Tags and Hypothesis
- **State:** merged
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #93 (85291f2, 2026-12-28)
- **Rule:** from R1
- **Folder:** pyproject.toml, uv.lock, docs
- **Needs:** the spec merged

## T02 · What is claimed
- **State:** active
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R1, R2, R3, R4
- **Folder:** tellback, .tellback
- **Needs:** T01

## T03 · What a run shows
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R12, R13
- **Folder:** tellback, .tellback
- **Needs:** T02

## T04 · Breaks
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R5, R6, R6a
- **Folder:** tellback, .tellback
- **Needs:** T03

## T05 · Reviews
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R7, R8, R10, R11
- **Folder:** tellback, .tellback
- **Needs:** T04

## T06 · The page
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R9, R16
- **Folder:** tellback
- **Needs:** T05

## T07 · Records, tagged
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R1, R5, R7
- **Folder:** harness/records, harness/adapters, .tellback
- **Needs:** T04

## T08 · Records, the missing kinds
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R2
- **Folder:** harness/records, harness/adapters
- **Needs:** T01, T07

## T09 · The CI job
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R14
- **Folder:** .github
- **Needs:** T06, T07
