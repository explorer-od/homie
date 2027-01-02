---
id: 024
title: A patch without a connection only says so
status: approved
owner_approved: 2027-01-02
folders: [patch, tests]
contracts: none
risk: Normal
---
# 024 · A patch without a connection only says so

## Why

Rule R10 of spec [020](../020-one-patch-program/spec.md) asks a patch to keep running timers and the last shared
list when it cannot reach Homie. That needs a saved copy, a new message and rules for power cuts. The owner chose
not to build it.

## What will be true afterwards

This replaces rule R10 of spec 020. The rest of spec 020 stands.

- **R1** When a patch cannot reach Homie, it says there is no connection on whatever it has: screen, light or speaker.
- **R2** It never looks as if it is listening, and it records nothing.
- **R3** Mute and volume still work.
- **R4** It keeps no copy of timers or lists.

## Examples

| Given | When | Then |
|---|---|---|
| A patch that cannot reach Homie | Somebody holds Talk | It says there is no connection, and records nothing |
| The same patch | Somebody presses mute or changes the volume | It does as asked |
| A timer set from this patch | The connection is down when the time comes | The patch does not ring |
| The connection comes back | Somebody holds Talk | The patch listens as usual |

## Not included

- Any change to how the home rings a timer or sends it to phones.

## Privacy and safety

The patch keeps less than before. A person relying on a patch for a kitchen timer is not told by it while the
connection is down; the owner accepts this.

## Questions for the owner

None open. The owner decided this on 2 January 2027.

## How we'll know

Each example passes on a pretend patch.
