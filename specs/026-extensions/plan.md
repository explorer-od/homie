# Plan for 026 · Extensions that Homie can explain, suggest and use

**Spec:** [026](spec.md), approved on 2 January 2027
**Read first:** the SPEC.md of [contracts](../../contracts/SPEC.md), [registry](../../harness/registry/SPEC.md),
[gate](../../harness/gate/SPEC.md), [runner](../../harness/runner/SPEC.md), [adapters](../../harness/adapters/SPEC.md),
[app](../../harness/app/SPEC.md) and [connections](../../items/connections/SPEC.md)

## Approach

An extension is an ordinary item, `item.json`, with one new file beside it, `extension.json`. The new file says what a
person needs to know (what it does, needs and sends) and what Homie needs to connect (address, sign-in, tools). The
checked list is the folder `items/connections/`: an entry is on it because a reviewed change put it there. The registry,
gate, approvals, grants and undo that exist today keep doing their work. What is new is connecting from the phone,
which today takes a setting and a restart, and telling the AI what it has and lacks.

**Considered instead:** reading a public registry of MCP servers. It offers thousands, and nobody has checked that they
don't pay, send or delete. R7 covers the one that somebody really wants.

## Applicable decisions

All three are still proposed in the [register](../../docs/decisions/README.md), though the owner agreed to their
direction. The approval of spec 026 covers their use here.

- [0012](../../docs/decisions/0012-simple-extensions.md): an extension is a file and a server, not code inside Homie.
- [0007](../../docs/decisions/0007-encrypted-files.md): sign-ins are kept in the home's encrypted store.
- [0017](../../docs/decisions/0017-engine.md): the AI chooses, and can act only through the harness.

No new library is needed. The pinned `mcp` 2.4.1 includes the sign-in flow (`OAuthClientProvider`).

## Boundaries and vocabulary

| Effect | Owner | Rule |
|---|---|---|
| What an entry may say | contracts | CON-3 |
| Reading the list, connected or not, whose account | harness/registry | REG-1, REG-2 |
| Which tools look, change or are blocked | harness/gate | GATE-4 |
| Proposals, hand-over, one default for each kind of job | harness/runner, harness/app | RUN rules, APP-1 |
| Talking to a server, signing in | harness/adapters/mcp_client | ADP-1, ADP-2 |
| The phone screen | app/screens | its own SPEC.md |
| The four entries, and our weather and Spotify servers | items/connections | CNX-1, CNX-2 |

- "Extension", "checked list" and "kind of job" are added to the vocabulary. "Extension" is an item that connects an app.
- **Conflict to settle in T07.** [items](../../items/SPEC.md) says an item never reaches a website or key, while
  `items/connections` owns servers that must. The servers are separate programs in their own containers, and Homie never
  loads their code. T07 writes that into both files. It changes no other item.

## Files

| File | Create or change | Its one job |
|---|---|---|
| `contracts/schemas/homie.extension.1.schema.json` | create | The checked list entry |
| `items/connections/{weather,calendar,spotify,instamart}/` | create | `item.json` and `extension.json` for each app |
| `items/connections/{weather,spotify}/server.py` | create | Our two small MCP servers |
| `harness/registry/extensions.py` | create | Read the list. Keep what is connected, by whom, and the tools as reviewed |
| `harness/adapters/mcp_client/{client,sign_in}.py` | change, create | Several inputs for a tool. Sign-in and keeping it |
| `harness/adapters/mcp_client/address.py` | create | Which addresses may be used at all |
| `harness/gate/gate.py` | change | Tool facts from the connected entry. Settings proposals |
| `harness/app/extensions_api.py` | create | Phone routes: list, preview, connect, sign in, remove |
| `harness/app/proposals.py` | create | What Homie may propose, and carrying out a yes |
| `harness/runner/hand_over.py` | create | From Homie's list into a cart, checked before and after |
| `app/screens/extensions.js` | create | The phone screen |
| `compose.yaml`, `tests/standins/apps.py` | change, create | The two servers. Pretend versions of the four apps |
| `tests/journeys/test_extensions.py` | create | Two homes, all four apps, from adding to removing |

`harness/app/runtime.py` has 378 of its 400 lines, so new work goes in the files above and is only joined there.

## Between the parts

- **`homie.extension/1`**: `id`, `item` (the item's ID), `kind` (`weather`, `calendar`, `music`, `groceries`), `summary`,
  `needs`, `sends`, `remove` in English, Hindi and Marathi, `address`, `sign_in` (`none` or `person`, with `scopes`), and
  `tools`. Each tool has `name`, `effect` (`looks`, `changes` or `blocked`) and `inputs`: a flat list of `name`, `type`
  (`text`, `number`, `time`, `choice`), `required`, a longest length and `into`, the place in the tool's own input.
  A tool the entry doesn't name is blocked.
- **Inputs.** The AI sends one JSON object as the value. The harness checks it against `inputs` before the gate sees it,
  so the yes covers the exact values. An old item with a single value works as before.
- **Default app (R9).** `homie.preferences/1` already keeps one choice for each slot, for the family and for a person.
  The slot is `app.` and the kind of job. So the second format that the spec allows isn't needed.
- **Connected state**, encrypted, for each home and person: entry ID, digest of the entry, digest of the server's own
  tool list, and the sign-in. If either digest changes, the extension is off until somebody reviews it (REG-2).
- **Three built-in abilities** for the AI: `homie.have` (R2), `homie.lack` with a kind of job from the list or `other`
  (R3), and `homie.propose` (R4) with one change out of a closed list: add, update or remove an extension, default app,
  personality, a patch's name, language. There is no value for who may ask, permissions, homes, undo or spending, so R5
  holds because it can't be said.
- **A proposal** is a `homie.approval/1` that only the admin, or the person for their own things, is offered. After a yes
  for an extension the phone opens its preview, where the signing in happens. Yes never switches it on by itself.
- **Looking things up (R10)** is a grant from spec 006 for each `looks` ability, for the patches chosen while connecting.
  It shows among the wider yeses and stops there.
- **Hand-over (R8, R11)**, in this order: read the list, search, read the cart, ask with the whole new cart, read the
  cart again, fill it, read it a third time, then clear only the items found there. If the cart changed while the
  question waited, ask again. If the last read fails, say so and keep the list.
- **Errors**: `not_connected`, `sign_in_needed`, `unreachable`, `changed`, `blocked`. Each has one fixed sentence in three
  languages that names the app.

## Order

```
T01 ─ T02 ─ T03 ─ T04 ─ T05 ─ T06 ─ T12
T01 ─ T07 (weather) ─ T08 (calendar) · T09 (Spotify) · T10 (Instamart)   after T05
T11 (servers by address) after T05
```

T01 goes first and the owner merges it. T08, T09, T10 and T11 write different files and can run together. Everything
that writes `harness/app` runs one at a time, also against specs 008 and 020. Building starts after the patch pieces
that exist today are merged, as the owner chose.

**First useful stop: T07.** From then the weather works from start to finish, with no account.

## What could go wrong

- **Signing in from a phone.** Google and Spotify accept a return address only if it is registered, and it must be https
  or this computer itself. T04 supports signing in from the browser on the computer that runs Homie. A phone needs the
  home to have an https name, which is a separate decision for the owner.
- **Google and Spotify need an app registered by the owner.** Its ID and secret go into settings files the owner makes.
  No agent enters or reads them.
- **Swiggy may refuse real use.** T10 is then tested against the pretend shop and stays off.
- **What the apps really ask for.** Google's and Swiggy's inputs were read from their public pages, if at all. T08 and
  T10 begin by comparing the entry with the server's own tool list, after the owner has signed in.
- **An app's words reach the AI.** Nothing that an outside tool returned goes into a later AI call without the export
  yes of spec 008 (R9). T05 uses that piece. If it isn't merged by then, T05 waits.
- **An address that points inside the home (R7).** Only https, no private or local address, checked on the address
  actually connected to, and no following to another one.
- **A server that says a tool only looks.** That is its own claim, and the phone says so. Such a tool still asks every
  time, and a tool that doesn't make the claim can't be used.
- **Going back.** Removing the entry leaves the item unknown, which today already means off. Kept sign-ins are deleted
  with the connection, and with the home.
