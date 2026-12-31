# 018 · Everyday household usability implementation plan

Approved [requirements](spec.md), 31 December 2026. Base `2c58c63`.
Uses the existing Python harness, encrypted `SqlCipherStore`, and zero-build browser phone UI
with no additional packages.

## Order and ownership

One writer per task. Follow [tasks](tasks.md). Start with **T01** (phone pairing persistence &
Sign Out) so every subsequent browser test and real household session stays paired across
reloads. Then build generic collection mutations (**T02**), the phone Lists UI (**T03**),
admin member/patch management (**T04**), the portable clock/reminders skill (**T05**), and
end-to-end verification (**T06**).

## Files and interfaces

- `app/client/client.js`, `app/screens/screens.js`, `app/screens/index.html`, `app/screens/strings.js`:
  `localStorage` token persistence, automatic reconnect on reload, Sign Out / Forget button,
  and immediate token purge on `401` / `1008` revocation (R1).
- `harness/runner/runner.py` & `items/skills/lists/item.json`:
  generic `collection.remove`, `collection.update`, and `collection.clear` actions with
  undo/receipt support and tighter phrase guards (R2, R6).
- `harness/app/lists_api.py`, `harness/adapters/web/http_server.py`, `app/screens/lists.js`:
  authenticated `GET /lists` and `POST /lists/{collection}/mutate` routes plus phone Lists
  screen in EN/HI/MR (R3).
- `harness/app/members_api.py`, `app/screens/members.js`:
  admin-only `POST /members/code`, `GET /patches`, and `POST /patches/ownership` routes plus
  phone Family & Patches management section (R4).
- `items/skills/reminders/item.json`:
  portable time/timer/reminder/notes skill using existing `collection.*` and clock ports (R5).

## Operations and evidence

Verify every task with `red:` then `green:` commits (`CON-10`), 100% statement and branch
coverage on Critical/Core folders, `./check fast`, real Playwright browser tests, and two-home
isolation across restarts.
