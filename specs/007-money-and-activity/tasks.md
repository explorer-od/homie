# Tasks for 007 · Money and activity

## T01 · Activity and limit contract
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R3, R7
- **Folder:** contracts
- **Needs:** nothing
- **Test:** add `homie.activity.1.schema.json`, generate typed model, reject negative limits and preserve unknown fields (CON-3), preserve backwards compatibility

## T02 · Encrypted activity ledger and rupee limits store
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R7
- **Folder:** harness/records
- **Needs:** T01
- **Test:** default ₹50/day limit on new home, atomic daily spend & top-up persistence across restarts, home isolation, and full home erasure

## T03 · Runner limit enforcement, worst-case booking and daily top-up
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R3, R4, R5, R7
- **Folder:** harness/runner
- **Needs:** T02
- **Test:** stop model at ₹50/day, book worst-case cost on unknown usage, keep local lists/phrases working, resume after admin +₹20 top-up, never switch provider

## T04 · Server wiring, phone routes and privacy-safe developer log
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R3, R4, R6
- **Folder:** harness/app
- **Needs:** T03
- **Test:** admin edits limits and approves top-up, member is refused on edits, private words stay filtered to owner, developer log contains step/decision/time/size/cost/model with zero words

## T05 · Phone Money and Activity screen
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R3
- **Folder:** app/screens
- **Needs:** T04
- **Test:** Playwright tests for daily activity list, cost display, admin limit edit & +₹20 top-up, member read-only view, EN/HI/MR translations

## T06 · End-to-end limit and top-up journey
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R3, R4, R5, R6, R7
- **Folder:** tests/journeys
- **Needs:** T05
- **Test:** Docker journey with recorded replies: hit ₹50 limit, confirm lists still work, see prompt on admin phone, confirm member cannot raise limit, add ₹20 as admin, hit new limit again across restart
