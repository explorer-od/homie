---
id: 010
title: Who may give a lasting yes
status: approved
owner_approved: 2026-12-26
folders: [CONSTITUTION.md, docs/REVIEW.md, docs/HOW-WE-WORK.md]
contracts: none
risk: Critical
---
# 010 · Who may give a lasting yes

## Why
Someone at home is asked "May I ask the shop for the price of soap?" every single time. They want to say yes once, for
a while or until they stop it, without that yes letting anything else out.

## What will be true afterwards

- **R1** Rule 5 of the constitution must say: "**Nothing leaves the home without a person's yes.** It covers those
  exact words, once, unless that person chooses something wider: what may go, to whom, and until a time or until they
  stop it. Each person decides this for their own things. Only the household admin can give a wider yes for the shared
  home, and never for another person's private things. Only a person can give a yes, never the AI, an item or a
  message, and they can stop it at any time. It ends when what goes or who gets it changes."
- **R2** The other pages that repeat the old rule must say the same as rule 5.

## Examples

| Given | When | Then |
|---|---|---|
| Asha said "until Sunday" to shop price lookups for herself | Asha asks the price of soap on Friday | It is sent without asking again |
| The same yes | Asha stops it on Saturday | The next lookup asks first |
| Asha is the household admin; Ravi keeps a private list | Asha gives the shared home a wider yes | Ravi's private things still do not go |
| Ravi is not the admin | Ravi tries to give the shared home a wider yes | It is refused |
| A yes for the pretend shop | The receiver changes | Homie asks again |

## Not included
Building it. [006](https://github.com/explorer-od/homie/pull/47) does that. Rule 2 is unchanged: no yes turns on
equipment, gas, locks or money.

## Privacy and safety
This widens what may leave a home. The limits above are the whole of the widening.

## Questions for the owner
None open.

## How we'll know
The checks pass, and the owner reads the new rule 5 and merges it.
