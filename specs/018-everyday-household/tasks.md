# Tasks for 018 · Everyday household usability

## T01 · Phone pairing persistence and Sign Out / Forget
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1
- **Folder:** app/client
- **Needs:** nothing
- **Test:** Playwright tests prove reload stays paired, code input clears on pair, Sign Out purges localStorage and clears private UI, and server 401/1008 revokes and purges localStorage

## T02 · Generic collection remove, update, and clear actions
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R6
- **Folder:** harness/runner
- **Needs:** nothing
- **Test:** remove, tick off, rename, quantity update, and clear work on shopping list and an unrelated collection across restarts; conversational false positives are not added

## T03 · Phone Lists screen and authenticated list routes
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R3
- **Folder:** harness/app
- **Needs:** T02
- **Test:** Playwright tests verify add, tick off, edit, remove, and clear on phone in EN/HI/MR with two-home isolation

## T04 · Admin family member and personal patch management
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R4
- **Folder:** harness/app
- **Needs:** T01
- **Test:** admin creates member code and assigns/clears personal patch via phone UI; non-admin gets 403; member pairs and uses personal patch end-to-end

## T05 · Portable clock, timers, reminders, and notes skill
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R5
- **Folder:** items/skills
- **Needs:** T02
- **Test:** reminders and notes skill runs on unmodified harness build across restarts with zero harness domain code

## T06 · End-to-end everyday household journey
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R3, R4, R5, R6
- **Folder:** tests/journeys
- **Needs:** T01, T03, T04, T05
- **Test:** real server + encrypted store + patch + Playwright phone: pair & reload, manage list from patch and phone, add member, set reminder, sign out & revoke
