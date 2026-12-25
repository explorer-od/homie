# Tasks for EXAMPLE · Add something to the shopping list

## T01 · Add one thing
- **Rule:** LIST-1, LIST-2 (from R1, R2)
- **Folder:** items/skills
- **Needs:** nothing
- [ ] Test written: `lists/add_test` › `adds the thing and names it, in three languages`
- [ ] Seen to fail, because: `add` says "not implemented"
- [ ] Least code that passes
- [ ] Tidied, still green
- [ ] `./check fast` passes
- [ ] Folder's SPEC.md updated with LIST-1 and LIST-2

## T02 · Don't add it twice
- **Rule:** LIST-3 (from R3)
- **Folder:** items/skills
- **Needs:** T01
- [ ] Test written: `lists/add_test` › `the same thing in other capitals or with spaces is one entry`
- [ ] Seen to fail, because: the list has two entries

## T03 · Say when it wasn't saved
- **Rule:** LIST-5 (from R5)
- **Folder:** items/skills
- **Needs:** T01, T02
- [ ] Test written: `lists/add_test` › `a failed save is never reported as added`
- [ ] Seen to fail, because: the answer says it was added

## T04 · The whole journey
- **Rule:** use `shampoo`, with LIST-1 to LIST-5
- **Folder:** tests/journeys
- **Needs:** T01, T02, T03, T05
- [ ] Test written: `shampoo` › spoken, repeated, undone, disk full, two homes
- [ ] Seen to fail with the lists item switched off

## T05 · Undo the exact addition
- **Rule:** LIST-4 (from R4)
- **Folder:** items/skills
- **Needs:** T01, T02, T03
- [ ] Test that undo within ten minutes removes only the receipt-bound entry in the same home.
- [ ] Refuse an expired or cross-home request. A second undo makes no change. A concurrent edit requires clarification.
- [ ] Capture failure before implementation, green result and independent review.
