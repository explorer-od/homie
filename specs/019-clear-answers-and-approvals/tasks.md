# Tasks for 019 · Clear answers and approvals

## T01 · Format fields
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R6
- **Folder:** contracts
- **Needs:** nothing
- **Test:** old messages without the new fields still pass; each new field is optional on approval, grant and preferences

## T02 · Unique names, and a wider yes that ends with its patch
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R3
- **Folder:** harness/front_door, harness/runner, harness/app, harness/adapters
- **Needs:** nothing
- **Test:** two pairings with one name at the same moment; the code still works after a refusal; an ended always is refused after a restart and leaves two open phones; the server's name replaces a client's on cards and entries; names that already clash; a second home with the same name

## T03 · Reading the home's own list does not ask
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7
- **Folder:** harness/gate
- **Needs:** nothing
- **Test:** only the local shared list read runs; an outside look-alike, a missing scope, a later send and list remove, change and clear keep their rules; a private read on a shared patch stays refused; a valid wider yes still works

## T04 · Replies that follow the speaker
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R5
- **Folder:** harness/app, harness/adapters
- **Needs:** nothing
- **Test:** Marathi then English under a Hindi family setting; mixed speech, also equal; ok keeps the language; speak in Marathi then English words; a new conversation

## T05 · Emergency reply from the home's setup
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R6
- **Folder:** items, harness/app
- **Needs:** T01, T04
- **Test:** family number, environment number, missing, invalid, stalled and failing reads within 1 second; no engine call; quoted speech in three languages; a non-admin write is refused; two homes

## T06 · Phone page
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R4, R6
- **Folder:** app
- **Needs:** T01, T02
- **Test:** patch name on cards and permissions; a private answer outlives later messages; Done on one of two cards; gone after reload, Sign Out and on another phone; only an admin sees the number setting

## T07 · Full journey
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1 through R7
- **Folder:** tests
- **Needs:** T03, T05, T06
- **Test:** every example in the spec on a live server, in three languages and after a restart
