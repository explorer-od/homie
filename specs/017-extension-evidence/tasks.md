# Tasks for 017 · Extension evidence

## T01 · Exercise generated items through a paired patch
- **State:** review
- **Holder:** Codex generation 2
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R10
- **Folder:** tests/journeys
- **Needs:** 016 T01
- **Test:** test_first_request.py runs two generated identifiers with working and missing parts over WebSocket

## T02 · Recover the same patch during a live session
- **State:** review
- **Holder:** Codex generation 4
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R10
- **Folder:** tests/journeys
- **Needs:** 017 T01
- **Test:** test_first_request.py withdraws and restores screen capability over the same paired socket

## T03 · Repeat generated package discovery under different names
- **State:** review
- **Holder:** Codex generation 6
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R8, R10
- **Folder:** tests/journeys
- **Needs:** T02
- **Test:** test_first_request.py installs two packages with the same operation and different phrases in both orders
