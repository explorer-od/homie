---
id: 023
title: Replies follow the speaker, with nothing remembered
status: approved
owner_approved: 2027-01-02
folders: [harness, app, tests]
contracts: none
risk: Normal
---
# 023 · Replies follow the speaker

## Why

Rule R5 of spec [019](../019-clear-answers-and-approvals/spec.md) asks Homie to remember a language for each
conversation and to work the language out itself. That needs word lists that miss ordinary sentences. The AI
already answers in whatever language it is spoken to, so the extra parts are not needed.

## What will be true afterwards

This replaces rule R5 of spec 019. The rest of spec 019 stands.

- **R1** Homie replies in the language of the words just said.
- **R2** For an answer from the AI, the AI chooses that language from the words. Homie keeps no word lists.
- **R3** A fixed reply, made without the AI, uses the language of the phrase that matched.
- **R4** Homie remembers no chosen language. Asking it to speak a language changes only the words said in it.

When the words show no language, such as “ok”, the language the request arrived with is used.

## Examples

| Given | When | Then |
|---|---|---|
| A conversation in English | Somebody asks in Marathi | The reply is in Marathi |
| The same conversation | The next words are in English | The reply is in English |
| Somebody said “Speak in Marathi” | They then ask in English | The reply is in English |
| The request arrived marked English | “आग लागली” matches an emergency phrase | The emergency reply is in Marathi |

## Not included

- Recognising speech, and which languages the speech service supports.
- The words on the phone page.

## Privacy and safety

Nothing new is sent anywhere. Fixed replies still choose their language inside the home.

## Questions for the owner

None open. The owner approved this on 2 January 2027.

## How we'll know

The examples pass as tests, and a live run with the AI switched on shows it following Hindi, Marathi and English.
On 2 January 2027, 42 typed made-up sentences sent to the model directly, not through Homie, were all answered in
the language used. Speech has not been tried.
