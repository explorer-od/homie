# Tasks for 002 · First working slice of the server

One pull request each, in this order. After **T07** you can start the server and talk to it from a stand-in.

## T01 · Checks cover server code
- **State:** done
- **Holder:** Claude (builder)
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TOL-2 (from R6, R13)
- **Folder:** tools, pyproject.toml, uv.lock, tests/standins
- **Needs:** the owner's approval
- [ ] Test written: `test_tol2_tests_outside_tools_are_run`
- [ ] Seen to fail, because: a product test that fails still passes `./check`, and server code at 95% is accepted
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T02 · Message formats and samples
- **State:** planned
- **Holder:**
- **Owner question:** Answered 25 December 2026: schema files are the source.
- **Blocker:**
- **Merge receipt:**
- **Rule:** CON-2, SCH-1, SCH-2, EXA-1, GEN-1 (from R2, R7)
- **Folder:** contracts
- **Needs:** T01
- [ ] Test written: `test_exa1_each_sample_passes_or_fails_as_named`
- [ ] Seen to fail, because: a sample with a missing field is accepted
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T03 · Ports and their fakes
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** PRT-1, PRT-2 (from R6)
- **Folder:** harness/ports
- **Needs:** T02
- [ ] Test written: `test_prt1_every_port_has_a_fake_that_passes`
- [ ] Seen to fail, because: the fake storage is not implemented
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T04 · Encrypted store for each home
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** REC-1, REC-2, REC-3, REC-5, REC-6 (from R3, R5, R9, R12)
- **Folder:** harness/records, harness/adapters
- **Needs:** T03
- [ ] Test written: `test_rec6_another_homes_key_opens_nothing`
- [ ] Seen to fail, because: one home can open another's file
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T05 · Pairing and keys
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** DOR-1, DOR-2, DOR-4, DOR-5 (from R2, R3)
- **Folder:** harness/front_door
- **Needs:** T04
- [ ] Test written: `test_dor4_a_code_works_once`
- [ ] Seen to fail, because: a used pairing code works again
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T06 · Server answers a stand-in
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** APP-1, APP-2, HAR-3 (from R1, R6)
- **Folder:** harness/app, harness/adapters, Dockerfile
- **Needs:** T05
- [ ] Test written: `test_har3_every_request_ends_with_one_answer`
- [ ] Seen to fail, because: a paired patch gets no answer
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T07 · Four stand-in patches
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** PAT-2 (from R10)
- **Folder:** tests/standins
- **Needs:** T06
- [ ] Test written: `test_pat2_nothing_is_sent_unless_held`
- [ ] Seen to fail, because: a stand-in sends words without the talk control
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T08 · Item list and the gate
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** REG-1, REG-5, GATE-1, GATE-2, GATE-7 (from R8)
- **Folder:** harness/registry, harness/gate
- **Needs:** T07
- [ ] Test written: `test_gate2_anything_not_listed_is_refused`
- [ ] Seen to fail, because: an unlisted ability is allowed
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T09 · Run one ability
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** RUN-1, RUN-2 (from R6, R8)
- **Folder:** harness/runner
- **Needs:** T08
- [ ] Test written: `test_run1_nothing_runs_without_a_fresh_yes`
- [ ] Seen to fail, because: an ability runs without a yes from the gate
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T10 · The shopping list skill
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** SKL-1, ITM-2, PLA-1, PLA-2 (from R4, R5)
- **Folder:** items/skills, harness/planner
- **Needs:** T09
- [ ] Test written: `test_pla1_a_known_phrase_needs_no_model`
- [ ] Seen to fail, because: shampoo is over is not understood
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T11 · Fit the answer to the patch
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** DEL-2, DEL-3, REG-5 (from R7)
- **Folder:** harness/delivery
- **Needs:** T10
- [ ] Test written: `test_del2_every_mix_of_parts_gets_an_answer`
- [ ] Seen to fail, because: a light-only patch gets no signal
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T12 · The whole shampoo journey
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** JOU-2, TST-1, HAR-2 (from R1 to R13)
- **Folder:** tests/journeys, docs, README.md
- **Needs:** T11
- [ ] Test written: `test_shampoo_from_bathroom_to_fridge`
- [ ] Seen to fail, because: the journey has no list skill switched on, and a core folder that names it is accepted
- [ ] Least code that passes, `./check` passes, folder SPEC.md updated

## T14 · Say so when nobody knows whether it was saved
- **State:** review
- **Holder:** builder
- **Owner question:** Is this the wording you want?
- **Blocker:**
- **Merge receipt:**
- **Rule:** HAR-3 (from R6). A save whose reply comes too late may have been made, so "I couldn't save that" can be wrong.
- **Folder:** harness/app
- **Needs:** T06
- [x] Test written: `test_har3_a_save_that_nobody_confirmed_is_called_unsure`
- [x] Seen to fail, because: the answer said that nothing was saved, though the entry was there
- [x] Least code that passes, folder SPEC.md updated
