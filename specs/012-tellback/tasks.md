# Tasks for 012 · Tellback

The pull requests of [the plan](plan.md), in its order. Which requirement each one serves was read from the plan and the
spec after the fact. The prototype of #75 (6a86c46, 2026-12-28) already holds a first form of T04, T06, T07, T08 and T09. They
stay active until each does what the spec asks.

## T01 · Constitution rule 15
- **State:** merged
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #87 (b53034b, 2026-12-28)
- **Rule:** the exception that the spec needs before anything else
- **Folder:** CONSTITUTION.md
- **Needs:** nothing

## T02 · Homie's checks learn the folder
- **State:** merged
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #88 (b77445f, 2026-12-28)
- **Rule:** TOL-1 (from R15)
- **Folder:** tools
- **Needs:** T01

## T03 · Method and skill file
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R8, R11, R18
- **Folder:** .claude, AGENTS.md, docs
- **Needs:** T01

## T04 · The map
- **State:** active
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R1, R12, R13, R14, R15, R17
- **Folder:** tellback, .tellback
- **Needs:** T02

## T05 · Scenarios
- **State:** merged
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #89 (8d13655, 2026-12-28)
- **Rule:** from R2, R3
- **Folder:** harness/app
- **Needs:** T02

## T06 · Runs
- **State:** active
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TEL-1, TEL-2, TEL-3, TEL-5 (from R2, R3, R4, R10)
- **Folder:** tellback
- **Needs:** T04, T05

## T07 · Health
- **State:** active
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TEL-6 (from R5, R6)
- **Folder:** tellback
- **Needs:** T06

## T08 · tellback check
- **State:** active
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TEL-4 (from R8, R9, R16)
- **Folder:** tellback, .tellback
- **Needs:** T04

## T09 · tellback review
- **State:** active
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TEL-1, TEL-6 (from R7)
- **Folder:** tellback
- **Needs:** T07, T08

## T10 · Homie uses it
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** from R11
- **Folder:** tools, .github
- **Needs:** T09
