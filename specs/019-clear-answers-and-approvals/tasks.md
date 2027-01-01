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
- **Test:** old messages without the new fields still pass; a patch cannot set its own name on a card

## T02 · Unique names, and a wider yes that ends with its patch
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R2, R3
- **Folder:** harness/front_door, harness/runner
- **Needs:** nothing
- **Test:** two pairings with one name at the same moment; the code still works after a refusal; an ended always is refused after a restart; a second home with the same name

## T03 · Reading the home's own list does not ask
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R7
- **Folder:** harness/gate
- **Needs:** nothing
- **Test:** read after outside text runs; a send, a change and a private read after outside text still ask

## T04 · Replies that follow the speaker
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R5
- **Folder:** harness/app, harness/adapters
- **Needs:** nothing
- **Test:** Marathi then English under a Hindi family setting; mixed speech; ok keeps the language

## T05 · Emergency reply from the home's setup
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R6
- **Folder:** items, harness/app
- **Needs:** T01, T04
- **Test:** number set, not set and unreadable; the engine is never called; two homes with different numbers

## T06 · Phone page
- **State:** open
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R4, R6
- **Folder:** app
- **Needs:** T01, T02
- **Test:** patch name on cards and permissions; a private answer outlives later messages and is gone after a reload; only an admin can set the number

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
