# Tasks for NNN · Title

Each task takes one sitting, has one declared write set and ends green.

## T01 · Short name
- **State:** planned
- **Holder:**
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** GATE-4 (from R1)
- **Folder:** harness/gate
- **Needs:** nothing
- [ ] Test written: `file` › `name`
- [ ] Seen to fail, because: 
- [ ] Least code that passes
- [ ] Tidied, still green
- [ ] `./check fast` passes
- [ ] Folder's SPEC.md updated, or no change needed because:

## Scheduling contract

Record the exact files read and written, shared resources, pinned contract versions, predecessor task IDs, base commit, acceptance command, owner, risk, time and spend caps and cancellation point. Reject cycles and undeclared writes. One primary folder may require companion tests and documentation. Declare them before work begins.

## Engineering review

Answer for this task and each exposed operation. Who initiates it? Which current grant permits it? What may it read? What may it change? What is the deadline? How are duplicates handled? What happens on partial failure? What survives restart? Which evidence proves success? What is logged and audited? How does someone cancel, correct or recover it? Which tests establish those guarantees?
