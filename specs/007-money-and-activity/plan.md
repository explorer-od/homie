# 007 · See what Homie did and cost, and decide what happens at the limit

Approved [requirements](spec.md), 26 December 2026. Base fef1e92.
[Decision register](../../docs/decisions/README.md) keeps the approved 002, 005, and 006
architecture: no additional packages, no automatic provider fallback (R5), and no raw
speech in developer logs (R6).

```mermaid
flowchart LR
  Patch -->|request| Door[Front door]
  Door -->|verified home and actor| App[Harness app]
  App -->|local phrase| Lists[Local lists and phrases]
  App -->|model request| Runner[Job runner]
  Store[(Encrypted limits and activity)] <--> Runner
  Runner -->|limit reached| Phone[Admin phone page]
  Phone -->|admin top-up or limit edit| Door
  App -->|activity summary| Phone
```

## Order and ownership

One writer per task. Follow [tasks](tasks.md). Extend `contracts` with `homie.activity/1`
before changing storage, runner, server wiring, or phone screens. Existing homes start at
the default ₹50/day limit when no stored limit record exists, requiring no manual migration.
Roll back by disabling the phone limit-edit route while keeping conservative runner caps.

## Files and interfaces

- `contracts/schemas/homie.activity.1.schema.json` and `contracts/homie_activity_1.py`:
  versioned `homie.activity/1` snapshot contract (`CON-3` unknown fields preserved on read).
- `harness/records/activity.py` (`ActivityLedger`): encrypted per-home limits, daily rollover,
  top-up idempotency, optimistic `revision` locking, and owner-filtered activity history.
- `harness/runner/ledger_limits.py` (`HomeBudgetPolicy`): pre-call daily/total cap checks,
  worst-case cost booking on unknown usage (R7), and post-top-up resume without fallback (R5).
- `harness/app/runtime.py` and `harness/adapters/web/http_server.py`: authenticated routes for
  reading activity/limits (`GET /activity`) and admin-only limit/top-up edits (`POST /limits`).
- `app/client/client.js` and `app/screens/screens.js`: Money & Activity phone view, admin
  limit editor, and +₹20 top-up action.

## Operations and evidence

Only a household admin may edit limits or approve a daily top-up (R1, R3). Admin-writable
fields are `daily_limit_inr` (>= 0), `total_limit_inr` (>= 0, 0 = none), and a positive
`topup_today_inr` increment, submitted with the caller's expected `revision` (and a unique
`request_id` for top-ups). All other fields (`spent_today_inr`, `spent_total_inr`,
`limit_reached`, `entries`, `day`, `revision`) are server-owned and rejected on write.

A daily top-up (`topup_today_inr`) increases today's daily allowance only; if the household's
total limit (`total_limit_inr > 0`) is reached, the admin must raise `total_limit_inr` (a daily
top-up never bypasses the total cap). Duplicate ₹20 approvals carrying the same `request_id`
are idempotent: the store applies the top-up at most once and returns the existing result with
zero double credit. If another edit changed the stored `revision` first, the stale edit or
top-up is refused with a revision conflict so the admin reloads current values before retrying.

Non-admin members may read household activity and limits (R2), with private words visible only
to their owner. When model usage cannot be read, count the highest possible cost (R7). At the
limit, stop the model cleanly, say which limit was reached, and keep local lists and known
phrases working (R4). Never switch inference providers automatically (R5). Developer logs
record step, decision, time, size, cost, and model with zero spoken words (R6).

Verify every task with `red:` then `green:` commits, 100% line and branch coverage on
Critical/Core folders, `./check fast`, and offline Docker checks with recorded replies (zero
live spending in CI).
