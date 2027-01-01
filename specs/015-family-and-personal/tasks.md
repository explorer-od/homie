# Tasks for 015 · Family and personal settings

## T01 · Wire trials for four patch proxies
- **State:** review
- **Holder:** Codex generation 1
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7, R8
- **Folder:** tests/standins
- **Needs:** nothing
- **Test:** test_patch_environments.py verifies interleaved homes, degraded output and retries

## T02 · Choose permitted defaults
- **State:** review
- **Holder:** Codex generation 2
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3
- **Folder:** harness/gate
- **Needs:** T01
- **Test:** environment.py and test_environment.py exercise two members, denied accounts and explicit destinations

## T03 · Settings and conversation formats
- **State:** review
- **Holder:** Codex generation 3
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R4
- **Folder:** contracts
- **Needs:** T02
- **Test:** add schemas and generate types, reject extra identity fields and accept old requests

## T04 · Save settings by scope
- **State:** review
- **Holder:** Codex generation 4
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R5
- **Folder:** harness/records
- **Needs:** T03
- **Test:** race revision edits, fail a write, reopen and erase one home

## T05 · Phone login, claim and edit
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R5
- **Folder:** harness/app
- **Needs:** T04 and 006 T07
- **Test:** revoke mid-job and reject cross-user writes through the real phone route

## T06 · Clarify on the right output
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R4, R5
- **Folder:** harness/delivery
- **Needs:** T05
- **Test:** lose speaker, replace question, claim privately and expire

## T07 · Phone settings and source display
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R3
- **Folder:** app
- **Needs:** T06 and 006 T09
- **Test:** reset an override, refuse a family edit by a member

## T08 · Cart binding and verification
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R6
- **Folder:** harness/adapters
- **Needs:** T07
- **Test:** synthetic MCP readback, changed cart and unknown write outcome

## T09 · Full journey and health comparison
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1 through R8
- **Folder:** tests/standins
- **Needs:** T08
- **Test:** pair two homes, switch members, approve, restart, compare recordings and calls

## T10 · Fixes from using Homie like a household
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R4, R5
- **Folder:** harness/runner, harness/app, harness/adapters, app/screens
- **Needs:** T07
- **Test:** cancel a waiting question from its room, race it with a yes and a resend, close the card on open phones, cancel with the engine off, have the answering phone leave, break one connection while another speaks, refuse a used code and an impossible setting on the real page
