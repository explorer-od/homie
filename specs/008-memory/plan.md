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
  Store[(In-memory 10m / Encrypted 1d + Facts)] <--> App
  Gate -->|covered by grant only| Engine[AI engine]
  Engine -->|fact suggestion| Phone[Phone page approval]
  Phone -->|yes / no / delete / export grant| Door
```

## Order and ownership

One writer per task. Follow [tasks](tasks.md). Add `homie.fact/1` in `contracts` first,
then implement storage (`harness/records`), export-consent enforcement (`harness/gate` and
`harness/runner`), runtime and HTTP/WebSocket routes (`harness/app` and `harness/adapters`),
the phone-page Memory screen (`app`), and the two-home Docker journey (`tests/journeys`).

## Files and interfaces

- `contracts/schemas/homie.fact.1.schema.json` and `contracts/generated/homie_fact_1.py`:
  versioned `homie.fact/1` contract (`fact_id`, `home_id`, `owner_scope`, `owners`, `text`
  max 200 chars, `created_at`, `source_patch_id`, `from_outside`), preserving unknown fields
  on read (`CON-3`).
- `harness/records/memory.py` (`MemoryStore`):
  - Recent talk per `(home_id, patch_id, session_scope)` with setup mode `off`, `10m`
    (default, in-memory only, cleared on restart), or `1d` (encrypted in `SQLCipher`,
    expired after 86,400 s). Changing a patch's setting to `off` or shortening from `1d` to
    `10m` immediately deletes already-saved recent talk for that patch (owner decision,
    2 Jan 2027).
  - Lasting facts per home (at most 200 facts per home, each at most 200 characters),
    strictly scoped to either one person (`personal`) or the patch's shared owners (`shared`),
    with immediate deletion and full cleanup on `erase_home` (R4, R5, R6).
- `harness/gate/memory_export.py` (`ExportConsent` / `check_memory_export`):
  evaluates R9 before model dispatch — requires an active grant matching `(home_id,
  data_class, provider_receiver, owner)` with valid expiry (`until` or `always` until
  stopped). Only the household admin may approve exporting shared talk or shared facts;
  each person approves exporting their own personal talk or facts (owner decision,
  2 Jan 2027). Provider change or revocation invalidates prior export consent immediately,
  including across restarts and waiting approvals.
- `harness/runner/jobs.py` and `harness/runner/job_prompt.py`:
  attaches only the verified patch/asker's recent talk and owned facts that pass the R9
  export check (withholding uncovered context before dispatch), rechecks consent after
  restart or waiting approval, and ensures personal talk from a claimed session never leaks
  after returning a patch to shared (`claim_then_return_to_shared`).
- `harness/app/memory_api.py`, `harness/app/runtime.py`, and
  `harness/adapters/web/http_server.py`:
  authenticated endpoints to read/delete facts (`GET /facts`, `DELETE /facts/{id}`),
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
- Erasing a home clears all in-memory talk, encrypted 1-day talk, facts, and export grants.
- Every task follows `red:` then `green:` commits, 100% line and branch coverage on
  Critical/Core folders, `./check fast`, and offline Docker checks with two differently
  configured homes and restart.
