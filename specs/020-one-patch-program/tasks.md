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
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7, R8, R9
- **Folder:** contracts
- **Needs:** T01
- **Test:** old messages still pass; each new field is optional; the C header is made again and compared

## T03 · The harness's encrypted door and fingerprint
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R4
- **Folder:** harness/adapters
- **Needs:** T02
- **Test:** a copy with the same name and another certificate; the same fingerprint after a restart; a wrong main key; plain HTTP on the door; two homes

## T04 · Board list and self-tests
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2
- **Folder:** patch/boards, patch/parts
- **Needs:** T02
- **Test:** a pin used twice; a pin the chip reserves; each part missing, stuck and slow; every combination of failed parts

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
- **Folder:** tests
- **Needs:** T03, T05, T08
- **Test:** ten patches in two homes talk at once; a part breaks, the network drops and one patch restarts; the page refuses other computers; the microphone is off unless held

## T07 · SOUL.md and settings for each patch
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R6, R9
- **Folder:** harness/app, app
- **Needs:** T03
- **Test:** two patches with different souls; a soul that asks for rights; a member who is not an admin; an edit made twice at once; restart; two homes

## T08 · What a person sees and feels
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7, R10
- **Folder:** patch/shell
- **Needs:** T05
- **Test:** a sign within 0.1 seconds in every state; never looks as if listening when it is not; mute after a restart; the harness gone in every state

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
- **Rule:** R7
- **Folder:** harness/ports, harness/adapters, harness/app
- **Needs:** T03
- **Test:** silence, noise, too short and too long; service down; voice off; the recording is in no file, log or database afterwards

## T11 · Talking through a pretend patch
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7, R8
- **Folder:** tests, harness/app
- **Needs:** T06, T07, T08, T09, T10
- **Test:** every example of the spec in three languages with made voices, then by hand with this computer's microphone. Run the whole flow against the real server, name the side at fault for each problem (patch, server, message format or phone page) and fix it there, not at the other end

## T12 · The program for the chip, in the emulator
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R5
- **Folder:** patch/shell, patch/parts, .github
- **Needs:** T08, T15
- **Test:** the emulator starts the real file, joins, reconnects and refuses a false harness

## T13 · The fridge prototype
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R12
- **Folder:** patch/boards, tests/bench, docs
- **Needs:** T11, T12
- **Test:** the examples on the real board, seen by a person; anything not tried is listed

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

## T15 · Checks for the chip's own files
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R12
- **Folder:** tools
- **Needs:** T01
- **Test:** files that need Espressif's headers are built by its toolkit and tried in the emulator, and no other file can be excused from the host checks
