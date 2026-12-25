---
id: EXAMPLE
title: Add something to the shopping list
status: draft
owner_approved: 
folders: [items/skills, tests/journeys]
contracts: none
risk: Core
---
# EXAMPLE · Add something to the shopping list

*A worked example of how a spec should read. It isn't approved work.*

## Why
Someone in the shower notices the shampoo is over. By the time they reach a phone they've forgotten.

## What will be true afterwards
- **R1** When someone says a thing is over or needs buying, at any patch in the home, Homie must add it to the home's list.
- **R2** Homie must answer with the thing it heard, so a mistake is noticed: "Shampoo is on the list."
- **R3** If it's already on the list, Homie must say so and not add it twice.
- **R4** "Undo" within ten minutes must remove exactly what was added, subject to current access and an unchanged entry. Refuse an expired or unauthorized request. Ask for clarification if someone edited the entry.
- **R5** If the list can't be saved, Homie must say it wasn't added.

## Examples
| Given | When | Then |
|---|---|---|
| An empty list | "शॅम्पू संपला" at the bathroom patch | The list has शॅम्पू. The answer names it, in Marathi |
| Shampoo is on the list | "Shampoo is over" | "Shampoo is already on the list." One entry |
| Just added | "Undo" | The entry is gone. Other entries are untouched |
| A second person changed the same entry | "Undo" | Ask before changing anything. Preserve their edit |
| The disk is full | "Shampoo is over" | "I couldn't save that. Shampoo is not on the list." |
| Another home on the same cloud harness | "Shampoo is over" | The other home's list is unchanged |

## Not included
Ordering or paying: Homie never handles money. Amounts and brands: a later spec.

## Privacy and safety
The list belongs to the home, so any patch may show it. Nothing leaves the home. The words spoken are dropped once they have been understood.

## Questions for the owner
None.

## How we'll know
The journey `shampoo` passes in all three languages with the home setup and the cloud setup.
