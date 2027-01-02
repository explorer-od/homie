# Plan for 026 · Extensions that Homie can explain, suggest and use

**Spec:** [026](spec.md), approved on 2 January 2027
**Read first:** the SPEC.md of [contracts](../../contracts/SPEC.md), [registry](../../harness/registry/SPEC.md),
[gate](../../harness/gate/SPEC.md), [runner](../../harness/runner/SPEC.md), [adapters](../../harness/adapters/SPEC.md),
[app](../../harness/app/SPEC.md) and [connections](../../items/connections/SPEC.md)

## Approach

An extension is an ordinary item, `item.json`, with one new file beside it, `extension.json`. `item.json` stays the
only place that says what Homie may do and with which tool. The new file says how to connect, and holds the words a
person reads. The checked list is a folder of such pairs: an entry is on it because a reviewed change put it there. It
is read each time the list is opened, so a new entry needs no restart and no change to the program (016 R10). The registry,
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
| Which abilities may run, and who may give a wider yes | harness/gate | GATE-4 |
| Off, removed, and the settings version | harness/registry, harness/runner | REG-2 |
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
| `harness/gate/gate.py` | change | An ability's facts from the reviewed item. Settings proposals |
| `harness/app/extensions_api.py` | create | Phone routes: list, preview, connect, sign in, remove |
| `harness/app/proposals.py` | create | What Homie may propose, and carrying out a yes |
| `harness/runner/jobs.py`, `harness/registry/registry.py` | change | Off reaches work in progress. The settings version |
| `harness/runner/hand_over.py` | create | From Homie's list into a cart, checked before and after |
| `app/screens/extensions.js` | create | The phone screen |
| `compose.yaml`, `tests/standins/apps.py` | change, create | The two servers. Pretend versions of the four apps |
| `tests/journeys/test_extensions.py` | create | Two homes, all four apps, from adding to removing |

`harness/app/runtime.py` has 378 of its 400 lines, so new work goes in the files above and is only joined there.

## Between the parts

- **`homie.extension/1`**: `id`, `item` (the item's ID), `kind`, `summary`, `needs`, `sends`, `remove` in English, Hindi
  and Marathi, `address`, `sign_in` (`none` or `person`, with `scopes`), `inputs` and `blocked`.
  - `kind` is a short word such as `music`: small letters, digits and `-`, 32 at most. The program holds no list of kinds
    and gives none of them a meaning (016 R11). Two entries with the same kind do the same job.
  - `inputs` belongs to an ability ID of the item. It is a flat list of `name`, `type` (`text`, `number`, `time`,
    `choice`), `required`, a longest length and `into`, the place in the tool's own input.
  - `blocked` names tools that no ability may ever use, such as checkout.
- **One source of truth.** The gate reads tool, effect and the other facts from `item.json` alone. A tool without an
  ability can't run. An entry is refused when it is read if an ability uses a blocked tool, leaves a fact unstated, or
  if `inputs` names an unknown ability. The gate trusts an ability's effect only while the item's digest is the one in
  the checked list. This replaces the fixed table `REVIEWED_ENDPOINT_TOOLS` for extensions. For a server by address (R7)
  Homie writes the item itself, with `looks` abilities only, and the gate asks every time and offers no wider yes.
- **Inputs.** The AI sends one JSON object as the value. The harness checks it against `inputs` before the gate sees it,
  so the yes covers the exact values. An old item with a single value works as before.
- **Default app (R9).** `homie.preferences/1` already keeps one choice for each slot, for the family and for a person.
  The slot is `app.` and the kind of job. So the second format that the spec allows isn't needed.
- **Connected state**, encrypted, for each home and person: entry ID, one digest over both files, a digest of the
  server's own tool list, and the sign-in. If either digest changes, the extension is off until it is reviewed (REG-2).
- **Preview and switching on** show the four facts of each ability: whose information it uses, whether it looks or
  changes, whether anything leaves and to whom, and whether it can be undone. Then they ask for a yes (009 R2).
- **Off and removed are two things.** Off keeps the sign-in, so it can be switched on again after the same preview.
  Removed deletes the sign-in too. Off, removed, signed out and a changed digest all do the same to work in progress,
  in one write (009 R3, 016 R15): the abilities are no longer offered, waiting questions close, their yeses and wider
  yeses end, and a job that already started is refused at its next step. A change already sent is looked up by its own
  receipt and never sent again. Each job checks this right before every call, not only when it starts.
- **Settings version.** Connecting, on, off, removing and a new default each raise the home's settings version in that
  same write, and every job records the version it ran with (009 R4). If two phones change settings at once, one wins
  and the other sees a fresh preview. Going back to an earlier version stays with spec 009. Such a return never brings
  back a sign-in or a yes.
- **Three built-in abilities** for the AI: `homie.have` (R2), `homie.lack` (R3) with a `kind` that the checked list has
  at that moment, or `other`, and `homie.propose` (R4) with one change out of a closed list: add, update or remove an
  extension, default app, personality, a patch's name, language. There is no value for who may ask, permissions, homes,
  undo or spending, so R5 holds because it can't be said.
- **A proposal** is a `homie.approval/1` that only the admin, or the person for their own things, is offered. After a yes
  for an extension the phone opens its preview, where the signing in happens. Yes never switches it on by itself.
- **Looking things up (R10)** is a wider yes from spec 006 for each `looks` ability, and 006 R4 to R7 decide who may give
  it, for one patch each:

  | Connected | Who gives it | For which patches |
  |---|---|---|
  | For the home, by the admin | The admin | Shared patches only |
  | The same | The person whose patch it is | Their own personal patch, asked there the first time |
  | A person's own account | That person | Their own personal patches only |
  | The same, at a shared patch | That person, once each time | Only in their confirmed session. No wider yes exists here |

  The phone offers only the patches that caller may choose, and the harness checks again when the yes arrives. Nobody,
  the admin included, can give one for another person's account. They are listed and stopped with the other wider yeses.
- **Hand-over (R8, R11)**, in this order: read the list, search, read the cart, ask with the whole new cart, read the
  cart again, fill it, read it a third time, then clear only the items found there. If the cart changed while the
  question waited, ask again. If the last read fails, say so and keep the list.
- **Errors**: `not_connected`, `sign_in_needed`, `unreachable`, `changed`, `blocked`. Each has one fixed sentence in three
  languages that names the app.

## Order

```
T01 ─ T02 ─ T03 ─ T13 ─ T04 ─ T05 ─ T06 ─ T12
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
