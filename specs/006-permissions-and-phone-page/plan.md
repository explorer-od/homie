# Plan for 006 · Permissions and the phone page

**Spec:** [spec.md](spec.md), approved 26 December 2026
**Read first:** the SPEC.md of contracts, harness/front_door, gate, runner, app and adapters

## Approach
A pairing code names what it makes: a patch, a member's phone or the admin's phone. The admin sets each patch as one
person's or shared by named people. The gate is given the wider yeses that exist and decides from them; it stores
nothing. The runner keeps them in the home's encrypted records and passes the current ones to the gate on each call.
The phone page is one HTML file and one script served by the web adapter, using the same sign-in token as a phone.

Considered and not chosen: keeping wider yeses inside the gate. A restart would lose them or a stop, and the gate
must store nothing.

## Applicable decisions
None are accepted. 0009 proposes a library for the full app and stays open; 0017 is followed as in 005.

## Boundaries and vocabulary
A "wider yes" is stored as a grant, the word already in the vocabulary. The boundary map does not change.

## Between the parts
- homie.approval/1 gains optional `offers` (which of once, until, always this person may choose), `lasts`, `until`
  and `claim`. Without them it means what it means today.
- homie.grant/1 is one grant: id, patch, ability, receiver, who gave it, when, when it ends, and whether it is stopped.
- Who owns a patch is a server record set by the admin with a command. It is not sent by a patch.

## Order
T01 formats, T02 front door, T03 gate, T04 runner, T05 app, T06 phone page, T07 trial. One at a time.

## What could go wrong
A stop that arrives during a call: the gate is asked again for each call, so it holds from the next one. A grant for
an item that has since changed: it is tied to the installed item's digest and no longer matches. Going back a
version: the new records are ignored and every step asks, as before.
