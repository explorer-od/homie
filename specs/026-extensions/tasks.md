# Tasks for 026 · Extensions that Homie can explain, suggest and use

Each task has one primary folder, its tests, its SPEC.md and this file. Every one begins with tests seen to fail, and
ends with `./check all` passing in Docker. Limits and words are in the [plan](plan.md).

## T01 · The format of a checked list entry
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** CON-3 (from R1)
- **Folder:** contracts
- **Needs:** nothing. The owner merges it
- [ ] Test written: `contracts/test_extension_format.py` › an entry without what it sends, with an unknown effect, with an input that has no longest length, or with a kind that isn't a short word is refused; a kind nobody has used before is accepted
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T02 · Read the checked list and keep what is connected
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** REG-1, REG-2 (from R1, R6)
- **Folder:** harness/registry
- **Needs:** T01
- [ ] Test written: `harness/registry/test_extensions.py` › reading the list makes no call; two homes and two people never see each other's connection; a changed entry or tool list is off; removing deletes the sign-in; an entry added while Homie runs is on the list; an entry whose ability uses a blocked tool, leaves a fact unstated or has inputs for an unknown ability is refused
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T03 · Tools with several inputs, and blocked tools
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** GATE-4, ADP-1 (from R10, R11)
- **Folder:** harness/gate, harness/adapters/mcp_client
- **Needs:** T02
- [ ] Test written: `harness/gate/test_extension_tools.py` › a tool without an ability, or a blocked one, is refused even with a yes; `extension.json` can't change an effect; one changed input needs a new yes; a wrong input never reaches the server
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T04 · Sign in on the app's own page
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** ADP-2 (from R6)
- **Folder:** harness/adapters/mcp_client
- **Needs:** T02
- [ ] Test written: `harness/adapters/test_sign_in.py` › a return with a wrong, used or another person's state is refused; no key or code in a log; an ended sign-in asks again
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T05 · Connect, preview and remove from the phone
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** APP-1 (from R1, R6, R10, R12)
- **Folder:** harness/app, app/screens
- **Needs:** T03, T04, T13, and spec 008's export yes
- [ ] Test written: `harness/app/test_extensions_api.py` and a browser test › a member can't add for the home; no restart is needed; the four facts show before every switching on; off keeps the sign-in and removing deletes it; the admin can't give a wider yes for a personal patch or another person's account; a member can't for a shared patch; a made-up patch in the request is refused; a change always asks; an app that is down is named and the rest works
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T06 · Say what Homie has and lacks, and propose
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** a new RUN rule (from R2, R3, R4, R5)
- **Folder:** harness/app, harness/runner
- **Needs:** T05
- [ ] Test written: `harness/app/test_proposals.py` › only what works at that patch is named; "play music" names Spotify; text from an app proposes nothing; no wording proposes a permission or a limit; a kind from a new entry works without a change to the program; "couldn't help" is logged without words
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T07 · Weather, from start to finish
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** CNX-1, CNX-2 (from the table)
- **Folder:** items/connections
- **Needs:** T05
- [ ] Test written: `items/connections/weather/test_weather.py` › only the town is sent; a reply that contains an order is only text; no reply is said clearly
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T08 · Google Calendar
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** CNX-1, CNX-2 (from the table)
- **Folder:** items/connections
- **Needs:** T05
- [ ] Test written: `items/connections/calendar/test_calendar.py` › deleting and inviting are blocked; another member's events never show; a shared patch without a session shows none
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T09 · Spotify
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** CNX-1, CNX-2 (from the table)
- **Folder:** items/connections
- **Needs:** T05
- [ ] Test written: `items/connections/spotify/test_spotify.py` › no speaker and no Premium are each said clearly; the server keeps no sign-in
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T10 · Instamart, the default app and handing over the list
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** a new RUN rule (from R8, R9, R11)
- **Folder:** harness/runner, items/connections
- **Needs:** T05
- [ ] Test written: `harness/runner/test_hand_over.py` › what was in the cart stays; a cart changed meanwhile asks again; an unclear reply keeps the list and is never sent twice; checkout is refused with a yes too; two apps ask once
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T11 · A server by its address
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** ADP-1 (from R7)
- **Folder:** harness/adapters/mcp_client, harness/app
- **Needs:** T05
- [ ] Test written: `harness/adapters/test_address.py` › private, local and moved addresses are refused; a tool that changes things is refused; every use asks and says "not checked"
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T12 · The whole journey in Docker, with two homes
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1 to R12 together
- **Folder:** tests
- **Needs:** T06 to T11
- [ ] Test written: `tests/journeys/test_extensions.py` › add, use, change the default, lose the connection, restart and remove
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## T13 · Off reaches work in progress, and settings have a version
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** REG-2 and a new RUN rule (from R1, 009 R3 and R4, 016 R15)
- **Folder:** harness/registry, harness/runner
- **Needs:** T03
- [ ] Test written: `harness/runner/test_switched_off.py` › off, removed, signed out and a changed digest each close a waiting question, end its yeses and refuse the next step of a started job, also after a restart; a change already sent is never sent again; each job records its settings version; of two changes at once one wins
- [ ] Seen to fail, because:
- [ ] Least code that passes
- [ ] `./check all` passes
- [ ] Folder's SPEC.md updated

## By hand, with the owner

After T12, with real accounts: the weather, one event, one song and one filled cart that nobody pays for. The owner signs
in. Each app is called working only after that.
