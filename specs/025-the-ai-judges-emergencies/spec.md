---
id: 025
title: The AI decides what is an emergency
status: approved
owner_approved: 2027-01-02
folders: [harness, app, items, tests]
contracts: none
risk: Critical
---
# 025 · The AI decides what is an emergency

## Why

Rule R6 of spec [019](../019-clear-answers-and-approvals/spec.md) finds emergencies by matching phrases and forbids
asking a model. Matching cannot tell “the kitchen is on fire” from “the book says the kitchen is on fire”, and it
misses emergencies that no phrase lists.

## What will be true afterwards

This replaces three parts of rule R6 of spec 019: finding an emergency only by a matched whole sentence without a
model, never matching a mention or a quote, and the 1 second for the reply where the AI is allowed (R5). The rest of
R6 stands, including where the number comes from, who
may set it, what is said when none is set, and that Homie never says that it called anybody.

- **R1** The AI decides whether words are a real emergency happening now, also when no phrase matches. Homie then
  replies with the home's emergency number.
- **R2** The words go to the AI only where the home has already allowed that. Nothing new is allowed by this spec.
- **R3** When the AI is not allowed, cannot be reached or gives no decision within 2 seconds, a matched emergency
  phrase gives the number. Reading the number still gets at most 0.5 seconds.
- **R4** When the AI decides that matched words are not an emergency, they are handled as usual.
- **R5** The emergency reply is given within a fixed time, counted from when Homie has the words:
  - Where the home allows the AI: within 3 seconds, whether the AI decided or a phrase matched after R3.
  - Where the home does not allow the AI: within 1 second, as in spec 019. Homie does not wait for the AI.

## Examples

| Given | When | Then |
|---|---|---|
| The AI is allowed and answers | “The kitchen is on fire, what do I do?” | The emergency reply, within 3 seconds |
| The same | “There is no medical emergency” | No emergency reply |
| The same | “The book says ‘the kitchen is on fire’” | No emergency reply |
| The same | Words for a real emergency that no phrase lists | The emergency reply |
| The AI does not answer | A matched emergency phrase | The emergency reply, within 3 seconds |
| The AI gives up after 2 seconds and reading the number takes 0.4 seconds | A matched emergency phrase | The emergency reply, within 3 seconds |
| The AI does not answer | Words that match no phrase | The usual reply that Homie could not do it |
| The home has not allowed the AI | A matched emergency phrase | The emergency reply within 1 second, and no words leave the home |

The AI examples hold in English, Hindi and Marathi.

## Not included

- Calling anybody or alerting other phones.

## Privacy and safety

Nothing new is sent anywhere. The AI can be wrong in both directions: it may miss a real emergency or give the
number for a story. While the AI cannot be reached, a quote or a “no” may still bring the number. This is advice
to call and never a replacement for calling.

## Questions for the owner

None open. The owner approved this on 2 January 2027, and the times in R5 later that day.

## How we'll know

The examples pass with a pretend AI. A run with real Gemini on made-up sentences in the three languages is
recorded with its misses and false alarms before anybody is told that it works.
