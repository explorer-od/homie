# Tasks for 020 · One program for every patch

Follow the [plan](plan.md). One pull request for each task.

## T01 · Checks for C files
- **State:** active
- **Holder:** Claude
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R11
- **Folder:** tools
- **Needs:** nothing
- **Test:** bad samples for each rule: a forbidden include, a hidden include, a function that is too long, a switched-off check, lines that no test runs, a missing compiler

## T02 · Message formats, also for C
- **State:** active
- **Holder:** Claude
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R7, R8, R9
- **Folder:** contracts
- **Needs:** T01, T18
- **Test:** old messages still pass; each new field is optional; the C header is made again and compared

## T03 · The harness's encrypted door and fingerprint
- **State:** active
- **Holder:** Claude
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R4
- **Folder:** harness/adapters, harness/app
- **Needs:** T02, T19
- **Test:** a copy with the same name and another certificate; the same fingerprint after a restart; a wrong main key; plain HTTP on the door; two homes

## T04 · Board list and self-tests
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2
- **Folder:** patch/boards, patch/parts
- **Needs:** T02, T17
- **Test:** each board list matches the wiring written in hardware/ (BRD-2); a pin used twice; a pin the chip reserves; each part missing, stuck and slow; every combination of failed parts

## T05 · Joining, trust and reconnecting
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R3, R4, R5
- **Folder:** patch/link, patch/setup
- **Needs:** T04
- **Test:** a broken setup text at every character; another fingerprint; a used and an expired code; a thousand refused connections; removal; random bytes as messages

## T06 · Pretend patches in Docker and the localhost page
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R11, R12
- **Folder:** tests, compose.yaml
- **Needs:** T03, T05, T08
- **Test:** ten patches in two homes talk at once; a part breaks, the network drops and one patch restarts; the page refuses other computers; the microphone is off unless held

## T07 · SOUL.md and settings for each patch
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R6, R9
- **Folder:** harness/records, harness/app, app (the existing members and patches page)
- **Needs:** T03
- **Test:** somebody unconfirmed who asks for private things at a shared patch is told to confirm on their phone, with the same words whether or not such things exist, and nothing is done; SOUL.md and settings are kept encrypted per home and survive a restart; SOUL.md is in nothing sent to a patch, in no log and in no speech service call, and the gate decides the same with and without it; two patches with different souls; a soul that asks for rights; a member who is not an admin; an edit made twice at once; restart; two homes

## T08 · What a person sees and feels
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7, R10
- **Folder:** patch/shell
- **Needs:** T05
- **Test:** sound buffers full, sent, given up and dropped are zeroed; a sign within 0.1 seconds in every state; never looks as if listening when it is not; mute after a restart; the harness gone in every state

## T09 · Pictures drawn by the harness
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R8
- **Folder:** harness/delivery, harness/adapters
- **Needs:** T02
- **Test:** the fixed list of Marathi, Hindi and mixed phrases compared with the browser's drawing; too long; every screen size; a private answer

## T10 · Sound to words
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7, R8
- **Folder:** harness/ports, harness/adapters, harness/records, harness/app, app
- **Needs:** T03, T07
- **Test:** consent in both directions with a pretend service that counts calls: none without a yes, zero calls for somebody unconfirmed at a shared patch (a guest, and a member saying private words) even with the admin's yes, a member confirmed by phone without their own yes makes no call even with the admin's, an environment that cannot be told, a confirmation that ends while the button is held, a personal patch without its owner's, a changed service, a stopped yes, a private reply for another member, two homes; silence, noise, too short and too long; service down; voice off; the recording is in no file, log or database afterwards

## T11 · Talking through a pretend patch
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7, R8
- **Folder:** tests, harness/app
- **Needs:** T06, T07, T08, T09, T10, T16
- **Test:** every example of the spec in three languages with made voices, then by hand with this computer's microphone. Made voices prove only the pretend level. Run the whole flow against the real server, name the side at fault for each problem (patch, server, message format or phone page) and fix it there, not at the other end

## T12 · The program for the chip, in the emulator
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R5
- **Folder:** patch/shell, patch/parts
- **Needs:** T03, T05, T08, T17
- **Test:** the emulator starts the real file, joins, reconnects and refuses a false harness

## T13 · The fridge prototype
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R12
- **Folder:** patch/boards, tests/bench, docs
- **Needs:** T11, T12, T16
- **Test:** continuity of every pin measured and signed by a named person (patch/boards); the examples on the real board, seen by that person, with the time from press to sign; anything not tried is listed

## T14 · Deliberate bugs in C files
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R4
- **Folder:** tools
- **Needs:** T05
- **Test:** a planted mistake that no test notices lowers the score; patch/link reaches 90% in the nightly run and the other patch folders 70%

## T15 · Which files are for the chip only
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R12
- **Folder:** tools
- **Needs:** T01
- **Test:** chip-only files are those under patch/shell/chip/ and no others. Refused: an Espressif header anywhere else, nested folders too; an include of chip/ from outside it; a link that leads into or out of it. Chip files keep the boundary and size checks. A change to chip files with no toolkit or emulator is a failure, not a pass. Made-up samples prove each, with no toolkit needed

## T16 · What a patch keeps when it is alone
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:** the successor spec that adds the message is not yet drafted or approved
- **Merge receipt:**
- **Rule:** R10
- **Folder:** contracts, patch/shell, harness/app
- **Needs:** T02, T08
- **Test:** running timers and the last shared list, nothing private; cut off before a timer ends, cancelled elsewhere meanwhile, restarted, reconnected: no timer is lost and none announced twice; a timer that ends while cut off is announced once, and the harness's late reminder with the same ID is then not announced again

## T17 · The emulator runs in the checks
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R12
- **Folder:** patch/shell, .github
- **Needs:** T15
- **Test:** on every later change to the patch, the chip program is built with ESP-IDF 6.1.1 with every patch source present at that revision linked and started in the emulator, so that a module left out of the build fails; a build that fails or an emulator that is missing stops the merge

## T18 · C headers made from the format files
- **State:** active
- **Holder:** Claude
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R11
- **Folder:** tools
- **Needs:** T01
- **Test:** names, limits and fixed values of each kind of field; two that would get one name; a word that C can't hold; a header changed by hand, out of date or without a format; the compiler accepts it

## T19 · Name the library that makes the certificate
- **State:** active
- **Holder:** Claude
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R4
- **Folder:** pyproject.toml, uv.lock
- **Needs:** T02
- **Test:** the locked version and its files are the ones that were there before; the server image still starts
