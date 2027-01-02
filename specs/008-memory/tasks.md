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
- **Test:** add `homie.fact.1.schema.json` (server-bound `home_id`, non-empty `owners`, 200-char text cap), generate typed model, preserve unknown fields (CON-3), verify format checks

## T02 · Recent talk, lasting facts, and durable export grants store
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R4, R5, R6, R9
- **Folder:** harness/records
- **Needs:** T01
- **Test:** off / 10m in-memory (gone on restart) / 1d encrypted (idle expiry >24h verified directly in store without reading), immediate purge on shortening/disabling, 200-fact and 200-char caps, single-owner personal facts, separate phone (`facts_for_person`) and patch (`facts_for_patch`) retrieval with same-home two-patch isolation, `claim_then_return_to_shared`, durable export grant storage with crash-interrupted provider-switch retry, replay-proof irreversible revocation (`save_grant` never un-stops a revoked id), permanent `A -> B -> A` invalidation across restart, full `forget_home` including retention settings

## T03 · Provider export consent policy gate (R9)
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R9
- **Folder:** harness/gate
- **Needs:** T01
- **Test:** admin-only export grant for shared talk/facts, per-person grant for personal talk/facts, local save or shop-tool yes never grants export, rejects before `granted_at` and at/after `ends_at`, provider change and revocation invalidate immediately, two-home isolation

## T04 · Per-call runner and engine R9 enforcement
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R2, R4, R6, R8, R9
- **Folder:** harness/ports, harness/runner, harness/adapters/adk
- **Needs:** T02, T03
- **Test:** follow-up within 10m ("Add two of those") uses talk; at 11m asks what to add; same-home two-patch fact isolation; recording provider revoking R9 consent between call 1 and call 2 inside one burst verifies zero revoked text on call 2; `remember_without_export`, `provider_change` (`A -> B -> A` across restart), `claim_then_return_to_shared`, `revoke_during_wait` across restart; zero talk or facts in logs

## T05 · Server wiring, fact approval/deletion and retention routes
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R4, R5, R7, R8, R9
- **Folder:** harness/app, harness/adapters/web
- **Needs:** T04
- **Test:** fact suggestion needs explicit phone yes showing exact words (including outside text), declining saves nothing, owners see and delete only their owned facts (shared fact with owner A absent from B's phone), deleted facts stay gone, member cannot approve shared export, runtime startup and background scheduler tick automatically remove expired >24h encrypted talk for an idle patch without any read or manual `purge_expired` call, zero talk/facts in developer logs

## T06 · Phone Memory screen
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1, R3, R4, R5, R7, R9
- **Folder:** app
- **Needs:** T05
- **Test:** Playwright tests for approving/declining a suggested fact showing exact words, viewing and deleting owned facts (private and unowned shared facts hidden from other members), changing recent-talk retention, and managing R9 export grants (admin-only for shared)

## T07 · End-to-end two-home memory and export-consent journey
- **State:** open
- **Holder:** agent
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** R1 through R9
- **Folder:** tests/journeys
- **Needs:** T06
- **Test:** offline Docker journey with two differently set up homes covering all spec examples ("Add two of those" at 1m vs 11m, tap no, private fact isolation, same-home two-patch isolation, `remember_without_export`, `provider_change` `A -> B -> A`, mid-burst revocation, `claim_then_return_to_shared`, `revoke_during_wait`, SQLCipher restart, and deleted fact staying gone)
