# Plan for 006 · Permissions and the phone page

**Spec:** [spec.md](spec.md), approved by the owner. See [approval.md](approval.md).
**Read first:** the SPEC.md of contracts, app, harness/front_door, registry, records, gate, runner, adapters, app/screens, app/client and app/vault

## Approach
A pairing code names what it makes: a patch, a member's phone or the admin's phone. The admin sets each patch as one
person's or shared by named people. The gate is given the wider yeses that exist and decides from them; it stores
nothing. The runner keeps them in the home's encrypted records and passes the current ones to the gate on each call.
The phone page is in `app/`: screens and wording in `app/screens`, and everything that talks to Homie (pairing, the
socket, sending an answer once) in `app/client`. The web adapter in `harness/adapters` only serves those files. The policy, who may answer and which lengths of yes they may give, is in the gate.

When multiple phones race to claim a job or pending question on a shared patch, the runner resolves claiming atomically
so exactly one claimant wins, invalidates stale prompts on other phones, and rechecks the recipient immediately before
delivering any queued answer so no claimed private answer ever leaks onto the shared patch.

Considered and not chosen: keeping wider yeses inside the gate. A restart would lose them or a stop, and the gate
must store nothing.

## Applicable decisions
None are accepted. 0009 proposes a library for the full app and stays open; 0017 is followed as in 005.

## Boundaries and vocabulary
A "wider yes" is stored as a grant, the word already in the vocabulary. The boundary map does not change.

## Outside tools that claim an undo (R11)
- Today the gate asks before every change an outside tool makes. This change adds the owner's way to lift that.
- The registry keeps, for one ability of one installed item digest, whether it runs without asking. A changed item has
  another digest, so it asks again.
- Set-up prints what the tool claims, says Homie cannot check it and that "undo" may not take it back, and asks. No
  answer means ask every time.
- The choice applies only to a change that stays in the home. Where words leave, running without asking is a wider yes:
  it is stored as a grant under R4 to R7 — from the admin for a shared patch/home ability, or from that person alone
  for a personal patch or personal data (an admin can never grant access to another person's private data).
- Receiver identity is bound to the verified resolved destination fingerprint (`target_digest`), not just the display
  name or connection alias. Remapping or reassigning a connection alias invalidates pending approvals and wider grants
  immediately, requiring fresh consent.
- The gate reads both and decides. The runner and the server make no rule of their own.

## Between the parts
- homie.approval/1 gains optional `offers` (which of once, until, always this person may choose), `lasts`, `until`
  and `claim`. Without them it means what it means today.
- homie.grant/1 is one grant: id, patch, item_id, item_digest, target_digest, ability, receiver, who gave it, when,
  when it ends, and whether it is stopped. Both `item_digest` (the installed item version) and `target_digest` (the
  resolved destination fingerprint) must match, so a changed item or rebound endpoint never matches.
- Who owns a patch is a server record set by the admin with a command. It is not sent by a patch.

## The page's sign-in and origin rules
- The page pairs with a code over `POST /pair` and keeps the token in memory only. It is never stored or put in an
  address. Reloading the page means pairing again. Storing a key on the phone is `app/vault`'s job and needs a later
  change.
- A browser cannot set an `Authorization` header on a WebSocket, so the page offers two subprotocols, `homie.v1` and
  `homie.token.<token>`. The server reads the token from the second, answers with `homie.v1` only and logs neither.
- A request with an `Origin` header is refused unless it is the server's own address, and so is a `Host` that is not
  the address the server was started on. Devices send no `Origin`.
- The page is sent with `Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self';
  connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'`.
- Everything Homie or a model wrote is put on the page as text, never as HTML.

## Order
T01 formats, T02 front door, T03 registry, T04 gate, T05 runner, T06 serving the page, T07 server wiring, T08 page
client, T09 screens, T10 trial. One at a time.

## What could go wrong
A stop that arrives during a call: the gate is asked again for each call, so it holds from the next one. A grant for
an item that has since changed: it is tied to the installed item's digest and no longer matches. Going back a
version: the new records are ignored and every step asks, as before.

## Trying the page
Playwright drives a real browser at phone sizes, in Docker and for tests only. T08 adds it, pinned, to the test packages.
