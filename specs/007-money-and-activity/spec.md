---
id: 007
title: See what Homie did and cost, and decide what happens at the limit
status: approved
owner_approved: 2026-12-26
folders: [app, contracts, harness, tests, docs, specs, compose.yaml, README.md]
contracts: adds homie.activity/1
risk: Critical
---
# 007 · See what Homie did and cost, and decide what happens at the limit

## Why
"Is this thing draining our money?" Limits are settings in a file today, and a family can't see what was done.
Builds on 006.

## What will be true afterwards
- **R1** The admin sets a daily and a total limit on the phone page, in rupees. A new home starts at ₹50 a day.
- **R2** The page shows each day: what Homie did, where anything went, and what it cost. Words that were sent are
  shown only to the person who may see them.
- **R3** When a limit is reached, the admin's page asks whether to add more today. Only the admin can.
- **R4** Until then the model stops, and lists and known phrases keep working. Homie says so.
- **R5** Homie never moves to another provider by itself. The engine port stays open, so a local model can be added
  by a later change.
- **R6** A developer log shows each step, decision, time, size, cost and model, and holds no words anyone said.
- **R7** If a cost can't be worked out, Homie counts the highest it could be.

## Examples
| Given | When | Then |
|---|---|---|
| ₹50 is used | A new request needs the model | Homie says the limit is reached; "add soap" still works |
| A member who is not the admin | Opens the limit | They can see it and can't change it |

## Not included
Bills from the provider, charts over months, limits per person, and a local model.

## Privacy and safety
The page shows household activity only to members of that home.
The price used is an estimate set high, so the real bill can differ.

## Questions for the owner
Approving this spec also says yes to these.

1. ₹50 a day is the starting limit.

## How we'll know
In Docker with recorded replies: reach the limit, see the question on the page, add ₹20, then reach it again.
