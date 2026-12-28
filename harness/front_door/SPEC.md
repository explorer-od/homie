# harness/front_door

Knows which home and which phone or patch is asking, from its key.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (patch pairing, key verification, revocation, per-source rate limits; family invites in a later slice) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Pairing patches and phones
- Sign-in, family invitations and recovery
- Limits on repeated tries

## Must never

- Trust a name, home or voice inside the request
- Say whether a home exists
- Decide what a known person may do

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md)
- **Used by:** [harness/app](../app/SPEC.md)
- **What others see:** issue_code, pair, verify, update_parts, remove, has, people, ownership, set_ownership, erase_home, on_erase (told the home being erased)

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| DOR-1 | The key alone decides the home and the person, and whether it may approve. Only a pairing code made for an approver makes one. | A valid key with another home’s name in the request |
| DOR-2 | A wrong key and an unknown home get the same answer in the same time. | Compare wording and timing |
| DOR-3 | A removed phone or patch is refused at its next message. | Remove during an open connection, and while it tells its parts |
| DOR-4 | A pairing code works once and runs out. | Use twice, use late, use from another home |
| DOR-5 | Repeated wrong tries slow down, for one home without affecting another. | Flood one home and time the other |

## Phones and owners

A pairing code says what it makes: a patch, a named member's phone, or the admin's phone. Only the admin's phone may
approve. Each patch is one person's or shared by named people, as the admin sets it; a patch nobody has set up is
shared by nobody. The front door records this and decides nothing with it.
Somebody is a person of the home while a phone of theirs that finished pairing is still paired; the admin of a home
from an earlier release counts. The front door reads this from the keys themselves and keeps no second list.
All phones that one person has without a gap share a membership, kept with the home's keys. A patch is given to that
membership, so it stops being theirs in the same write that removes their last phone. A patch of their own then belongs
to nobody until the admin assigns it again, and a new phone under the same name gets nothing back.
The home's keys are one value, written only over the value that was read. Two changes made at the same moment, also by
two processes, both hold.

## When things go wrong

| If | Then |
|---|---|
| The key store can’t be read | Refuse everyone and say the harness needs attention |
| Saving a new patch fails half way | Undo what was saved, keep the code usable and say the harness needs attention |
| Removing a phone or patch fails at its first write | It stays paired, with every patch as it was. The admin tries again |
| Removing it fails later | It is already refused and its person's last patches are already nobody's. Removing it again finishes |
| Others keep changing the home's keys | After 20 tries, change nothing more and say the harness needs attention |
| A phone or patch tells its parts while something else changes its record | Read again and write over that. If it was removed meanwhile, refuse it and leave the removal as it is. After 20 tries, say the harness needs attention |
| A source is slowed down | Refuse its pairing codes too, even the right one, with the same slowed answer |
| Many patches send one code at once | The code is taken before anything is saved, so only one pairs |
| A code is used at the very moment it runs out, or later | Refuse it, as a code that has run out; another home’s codes are unaffected |
| A home is erased | Erase it through the front door, which first removes its lines from the shared key list. A key of an erased home gets the same answer as an unknown key |

## Testing

Broken and random messages, plus everything in tests/tricks.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
