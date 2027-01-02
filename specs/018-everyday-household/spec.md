---
id: 018
title: Everyday household usability, list management, phone pairing persistence, and reminders
status: approved
owner_approved: 2026-12-31
folders: [app, harness, items, tests, specs, docs]
contracts: none
risk: Core
---
# 018 · Everyday household usability, list management, phone pairing persistence, and reminders

## Why

Real-household testing surfaced everyday gaps that block daily family use: refreshing the phone browser drops pairing permanently, families cannot remove/tick off/edit/clear shopping list items or view the list on the phone, admins have no UI to add family members or assign personal patches, and basic time/timer/reminder requests are unsupported.

## What will be true afterwards

- **R1 · Phone pairing survives refresh with explicit Sign Out (A4, D7):** The paired phone stores its bearer token in `localStorage` so reloading the browser stays paired and reconnects automatically. Successful pairing clears the code input. An explicit **Sign Out / Forget** button removes the stored token, disconnects the socket, and clears all private UI state. Server-side revocation (`401` on `/session` or WebSocket close `1008`) automatically purges the stored token and halts retries.
- **R2 · Full list management from any patch (B1):** Family members can remove an item, mark it bought / tick it off, rename it, update its quantity, or clear a collection through generic collection actions (`collection.remove`, `collection.update`, `collection.clear`) declared by the skill manifest.
- **R3 · View and edit household lists on the phone (B6):** Authenticated phone callers can read household collections (`GET /lists`) and add, tick off, edit, remove, or clear entries from the phone page in English, Hindi, and Marathi, with home isolation and optimistic/safe state refresh.
- **R4 · Admin management of family members and personal patches (B5):** Household admins can issue member pairing codes, view paired members and patches, and assign or clear personal patch ownership from the phone page (`POST /members/code`, `GET /patches`, `POST /patches/ownership`). Non-admin members are refused (`403`).
- **R5 · Local time, timers, reminders, and notes (B7):** A portable skill package provides current time, named timers/reminders, and quick notes using existing harness ports and persistence across restarts, with zero domain-specific rules in `harness/`.
- **R6 · Honest failure status and cleaner list matching (A7, C7):** Impossible or refused requests never report `status="done"`. Conversational `"is over"` false positives (such as `"the meeting is over"` or `"my patience is finished"`) are not blindly added to the shopping list.

## Examples

| Given | When | Then |
|---|---|---|
| A paired phone | The user refreshes the browser tab | The phone stays paired and reconnects without a new code |
| A paired phone | The user clicks Sign Out / Forget | The stored token is cleared, the socket closes, and private UI state disappears |
| A revoked phone | The user refreshes the browser tab | The server returns `401`, the stored token is purged, and reconnects stop |
| `"milk"` is on the shopping list | Someone says `"remove milk"` or ticks it off on the phone | `"milk"` is removed and stays removed across restart |
| An admin phone | Admin creates a pairing code for `"asha"` and assigns a personal patch | `"asha"` pairs and can use her personal patch without CLI commands |
| A non-admin phone | Member tries to issue a code or assign a patch | Server refuses with `403` and changes nothing |

## Privacy and safety

- Persisted phone tokens remain scoped to same-origin `localStorage`, are never placed in URLs, and are immediately purged on Sign Out or server revocation.
- All list, member, and reminder data stay encrypted per home in `SqlCipherStore` with strict two-home isolation (`CON-17`) and zero private words in logs (`CON-5`).

## Not included

- Push notifications while the browser tab is closed (deferred to a future installed-app spec).
- Music playback, phone calls, smart-light drivers, weather, or external calendar sync.

## Questions for the owner

- **Phone pairing persistence:** Approved by owner on 31 December 2026 (`localStorage` persistence with explicit Sign Out / Forget button and server-side revocation).
- **Priority:** Approved by owner on 31 December 2026 to follow Spec 007 (`T05`/`T06`) ahead of Specs 008 and 009.

## How we will know

Real Playwright browser tests and live-server journeys prove phone pairing survives reload, Sign Out and revocation purge `localStorage`, list add/edit/remove/clear work across patch and phone in EN/HI/MR, admin-only member & patch management enforces `403` for non-admins, and reminders survive restart across two isolated homes.
