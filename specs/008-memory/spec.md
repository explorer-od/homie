---
id: 008
title: Remember recent talk for a while, and lasting facts after a yes
status: approved
owner_approved: 2026-12-26
folders: [contracts, harness, tests, docs, specs, README.md]
contracts: adds homie.fact/1
risk: Critical
---
# 008 · Remember recent talk for a while, and lasting facts after a yes

## Why
"Add two of those." Homie forgets each request at once, and can't remember that the home buys the 1 litre shampoo.
Builds on 006.

## What will be true afterwards
- **R1** Homie keeps recent talk for each patch. Setup chooses off, 10 minutes or one day; the default is 10 minutes.
- **R2** Ten-minute talk is held in memory only and gone on restart. One-day talk is saved encrypted and removed
  after a day.
- **R3** Homie may suggest a lasting fact. It is saved only after a person says yes on the phone page.
- **R4** A fact from a personal patch belongs to that person. A fact from a shared patch belongs to the people who
  share it. One person's facts never reach a shared patch.
- **R5** Everyone a fact belongs to can see and delete it on the page. Deleted facts are not given to the model again.
- **R6** The model is given only the talk and facts of this patch and this asker. At a shared patch nobody has claimed,
  Homie knows the patch and not the speaker, so it gives only that patch's shared talk and facts. Erasing a home
  clears its talk, in memory and saved, and its facts.
- **R7** Outside text can't become a fact without a yes that shows the exact words.
- **R8** Logs hold no talk and no facts.

## Examples
| Given | When | Then |
|---|---|---|
| "Add shampoo" was said a minute ago | "Add two of those" | Two shampoo are added |
| The same, 11 minutes ago | The same | Homie asks what to add |
| "We buy the 1 litre shampoo" | The person taps no | Nothing is saved |
| Asha's private fact | Someone asks at the shared kitchen | It is not used and not mentioned |

## Not included
Search across old talk, facts learnt without a yes, and sharing a fact between homes.

## Privacy and safety
With an online model, recent talk and facts used in a request go to the provider. The setup screen says so.

## Questions for the owner
Approving this spec also says yes to these.

1. A home keeps at most 200 facts, each at most 200 letters.

## How we'll know
In Docker with two differently set up homes: the examples above, a restart, and a deleted fact that stays gone.
