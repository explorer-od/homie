# Tasks for 008 · Remember recent talk for a while, and lasting facts after a yes

## T00 · Plan and tasks
- **State:** review
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1 through R9
- **Folder:** specs
- **Needs:** nothing
- **Test:** documents check (`./check fast`)

## T01 · Fact contract (`homie.fact/1`)
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R3, R4, R5, R7
- **Folder:** contracts
- **Needs:** T00
- **Test:** add `homie.fact.1.schema.json`, generate typed model, enforce 200-char text cap and unknown-field preservation (CON-3), verify format checks

## T02 · Recent talk and lasting facts store
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R4, R5, R6
- **Folder:** harness/records
- **Needs:** T01
- **Test:** off / 10m in-memory (gone on restart) / 1d encrypted (expires after 24h), immediate purge on shortening/disabling, 200-fact and 200-char caps, personal vs shared isolation, `claim_then_return_to_shared`, two homes, full home erasure

## T03 · Provider export consent gate (R9)
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R9
- **Folder:** harness/gate
- **Needs:** T01
- **Test:** admin-only export grant for shared talk/facts, per-person grant for personal talk/facts, local save or shop-tool yes never grants export, provider change and revocation invalidate immediately, two-home isolation

## T04 · Runner context assembly and pre-dispatch R9 enforcement
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R4, R6, R8, R9
- **Folder:** harness/runner
- **Needs:** T02, T03
- **Test:** follow-up within 10m ("Add two of those") uses talk; at 11m asks what to add; `remember_without_export`, `provider_change`, `claim_then_return_to_shared`, `revoke_during_wait` across restart; zero talk or facts in logs

## T05 · Server wiring, fact approval/deletion and retention routes
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R4, R5, R7, R8, R9
- **Folder:** harness/app, harness/adapters
- **Needs:** T04
- **Test:** fact suggestion needs explicit phone yes showing exact words (including outside text), declining saves nothing, owners see and delete their facts, deleted facts stay gone, member cannot approve shared export, zero talk/facts in developer logs

## T06 · Phone Memory screen
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R4, R5, R7, R9
- **Folder:** app
- **Needs:** T05
- **Test:** Playwright tests for approving/declining a suggested fact showing exact words, viewing and deleting owned facts (private hidden from other members), changing recent-talk retention, and managing R9 export grants (admin-only for shared)

## T07 · End-to-end two-home memory and export-consent journey
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1 through R9
- **Folder:** tests/journeys
- **Needs:** T06
- **Test:** offline Docker journey with two differently set up homes covering all spec examples ("Add two of those" at 1m vs 11m, tap no, private fact isolation, `remember_without_export`, `provider_change`, `claim_then_return_to_shared`, `revoke_during_wait`, SQLCipher restart, and deleted fact staying gone)
