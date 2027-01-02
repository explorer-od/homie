# 008 · Remember recent talk for a while, and lasting facts after a yes

Approved [requirements](spec.md), 26 December 2026. Base `b88e1c1`.
[Decision register](../../docs/decisions/README.md) keeps the approved 002, 005, and 006
architecture: no additional packages, encrypted local storage (`SQLCipher`), and zero raw
talk or facts in developer logs (R8).

```mermaid
flowchart LR
  Patch -->|request| Door[Front door]
  Door -->|verified home, patch, actor| App[Harness app]
  App -->|recent talk + owned facts| Gate[Export gate R9]
  Store[(In-memory 10m / Encrypted 1d + Facts + Export grants)] <--> App
  Gate -->|checked before every outbound call| Engine[AI engine]
  Engine -->|fact suggestion| Phone[Phone page approval]
  Phone -->|yes / no / delete / export grant| Door
```

## Order and ownership

One writer per task. Follow [tasks](tasks.md). Add `homie.fact/1` in `contracts` first,
then implement storage (`harness/records`), export-consent policy (`harness/gate`),
per-call runner and engine enforcement (`harness/ports`, `harness/runner`,
`harness/adapters/adk`), runtime and HTTP/WebSocket routes (`harness/app` and
`harness/adapters/web`), the phone-page Memory screen (`app`), and the two-home Docker
journey (`tests/journeys`).

## Files and interfaces

- `contracts/schemas/homie.fact.1.schema.json` and `contracts/generated/homie_fact_1.py`:
  versioned `homie.fact/1` contract (`fact_id`, `owner_scope` in `personal | shared`,
  `owners` non-empty array, `text` max 200 chars, `created_at`, `source_patch_id`,
  `from_outside`), preserving unknown fields on read (`CON-3`). `home_id` is server-bound
  from the verified caller and store (never taken from the wire, matching `homie.grant/1`).
  Personal facts must have exactly one owner (`len(owners) == 1`), enforced on write.
- `harness/records/memory.py` (`MemoryStore` and `ExportGrantStore`):
  - **Recent talk (R1, R2):** per `(home_id, patch_id, session_scope)` with setup mode
    `off`, `10m` (default, in-memory only, gone on restart), or `1d` (encrypted in
    `SQLCipher`, removed after 86,400 s). Shortening from `1d` to `10m` or turning `off`
    purges already-saved talk for that patch immediately (owner decision, 2 Jan 2027).
    `purge_expired(home_id)` removes expired `1d` talk from encrypted storage even for
    idle, unread patches; `HomieRuntime` invokes it automatically on startup and on every
    background scheduler tick (`harness/app/clock_actions.py`), so unused patches expire
    without any read or manual call. `forget_home(home_id)` clears in-memory talk,
    encrypted talk, retention settings, facts, and export grants.
  - **Lasting facts (R4, R5, R6):** at most 200 facts per home, each at most 200 chars,
    strictly enforcing single-owner `personal` facts. Two distinct retrieval rules:
    1. **Phone view (`facts_for_person(home_id, person)`):** returns only facts where
       `person in fact.owners` (personal facts of `person` and shared facts owned by
       `person`). A shared fact from `kitchen` with `owners=["asha"]` is never shown on
       `ravi`'s phone.
    2. **Patch model context (`facts_for_patch(home_id, patch_id, *, patch_owners, verified_person)`):**
       on a personal patch or claimed session (`verified_person != ""`), returns `personal`
       facts where `fact.owners == [verified_person]` plus `shared` facts of `patch_id`
       where `verified_person in fact.owners`; on an unclaimed shared patch
       (`verified_person == ""`), returns only `shared` facts where
       `fact.source_patch_id == patch_id` and `set(patch_owners) <= set(fact.owners)`
       (never personal facts, and never shared facts from another unclaimed patch).
  - **Durable R9 export grants (`ExportGrantStore`):** stores encrypted export grants per
    home and tracks the home's active provider receiver. Switching provider (`A -> B`)
    revokes all active grants for other providers **before** updating `_active_provider`
    (and reconciles any unstopped grant whose `provider_receiver != active_provider` on
    every call), so an interrupted switch finishes full revocation on retry. Revocation is
    monotonic/irreversible: `save_grant` refuses to un-stop an already-revoked `grant_id`,
    so replaying an old grant payload never restores consent, and switching `A -> B -> A`
    (including across restart) always requires fresh consent with a new `grant_id`.
- `harness/gate/memory_export.py` (`ExportGrant`, `ExportCheck`, `check_memory_export`,
  `can_manage_export`):
  pure stateless R9 policy (no storage, time supplied as `now_s`). Requires a non-stopped
  grant with `grant.granted_at <= now_s` and (`ends_at == 0` or `now_s < ends_at`) matching
  `(home_id, data_class, owner_scope, owner, provider_receiver)`. Only the household admin
  may approve exporting shared talk or shared facts; each person approves exporting their
  own personal talk or facts (owner decision, 2 Jan 2027).
- `harness/ports/engine.py`, `harness/runner/jobs.py`, `harness/runner/job_budget.py`,
  and `harness/adapters/adk/engine.py`:
  - `Goal` accepts a per-call memory context supplier (`memory_for_call`) invoked by the
    engine adapter immediately before **every** outbound provider request inside a burst
    (including after a tool runs between call 1 and call 2).
  - If an export grant is revoked mid-burst while a tool runs, call 2 rebuilds its request
    from the fresh `memory_for_call()` output (withholding revoked talk/facts, and starting
    a fresh provider session without prior memory-bearing history so revoked text is never
    re-transmitted).
  - On restart or waiting approval resume, consent is rechecked before dispatch. Personal
    talk from a claimed session never leaks after returning a patch to shared
    (`claim_then_return_to_shared`).
- `harness/app/memory_api.py`, `harness/app/runtime.py`, and
  `harness/adapters/web/http_server.py`:
  authenticated routes to read/delete owned facts (`GET /facts`, `DELETE /facts/{id}`),
  approve/decline fact suggestions (always showing exact words, including outside-text
  origin for R7), edit recent-talk retention (`off` / `10m` / `1d`), and manage R9
  provider export grants; zero talk or facts in logs (R8).
- `app/client/client.js`, `app/screens/memory.js`, and `app/screens/screens.js`:
  phone-page Memory section showing pending fact approvals (with exact words), owned facts
  with delete buttons (R3, R5), patch recent-talk retention (`off` / `10m` / `1d`), and R9
  provider export consent controls (admin-only for shared, per-person for personal).

## Operations and evidence

- Default retention for existing and new homes is `10m` (in-memory only, zero migration).
- Saying `yes` to save a fact locally or to call a shop tool never grants R9 provider export.
- A fact suggested from outside text requires explicit phone approval displaying the exact
  words before saving (R7).
- Erasing a home clears all in-memory talk, encrypted 1-day talk, retention settings, facts,
  and export grants.
- Every task follows `red:` then `green:` commits, 100% line and branch coverage on
  Critical/Core folders, `./check fast`, and offline Docker checks with two differently
  configured homes and restart.
