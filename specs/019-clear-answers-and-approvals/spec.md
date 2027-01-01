---
id: 019
title: Clear approvals, replies that follow the speaker, and details from the home's setup
status: approved
owner_approved: 2027-01-01
folders: [contracts, harness, app, items, tests, specs, docs]
contracts: adds optional patch name to homie.approval/1; adds optional country and emergency number to homie.preferences/1, family scope only
risk: Critical
---
# 019 · Clear approvals, replies that follow the speaker, and details from the home's setup

## Why

“What does soap cost, and add it.” The phone asks twice, and neither card says which patch asked.
Somebody speaks Marathi and hears Hindi. “Fire in the kitchen” is answered with an American number.
These came from using Homie the way a household would.

## What will be true afterwards

- **R1 · The card names the patch.** When an approval waits on a phone, its card must show the name
  of the patch that asked, not the room, since a room can hold several patches. Homie takes the name
  from pairing, never from the request.
- **R2 · One name, one patch.** When somebody pairs a patch with a name another patch in that home
  already has, Homie must refuse, say that the name is taken, and leave the code usable for another
  name. Spaces at the ends and capital letters make no difference. Another home's names are never
  compared or mentioned.
- **R3 · A wider yes ends with its patch.** When a patch is removed, every “until” and “always” given
  to it must end at once and leave the phone page. The same device paired again starts with none.
  Each entry on the page names its patch.
- **R4 · A private answer stays until dismissed.** When a private answer reaches a phone page, it must
  stay in a card of its own until the person presses Done. Later messages must not replace it. It is
  kept only on the open page and is gone after a reload or Sign Out.
- **R5 · Replies follow the speaker.** Homie must reply in the language of the words just said, and
  follow a change of language from one sentence to the next. For mixed speech it uses the main
  language of the sentence. “Speak in Marathi” changes that conversation. When the words do not show
  a language, such as “ok”, it keeps the conversation's language, then the person's saved one when a
  key shows who they are, then the family's.
- **R6 · Emergencies use the home's setup.** When somebody describes an emergency, Homie must reply at
  once without a model. The number comes from the home's settings, for the environment the patch is
  in. No country, number or household phrase is written in the harness. When no number is set, Homie
  must say to call the local emergency number and must not guess one. It never says that it called
  anybody.
- **R7 · No yes to read your own shared list.** Reading the home's own shared list must not ask for a
  yes, even after an outside reply was read in the same request. Everything else stays as it is:
  anything that leaves the home asks, a change after outside text asks, and private things on a
  shared patch ask.

## Examples

| Given | When | Then |
|---|---|---|
| Two patches in the kitchen, “Fridge” and “Counter” | “What does soap cost?” is said at Fridge | The card says Fridge asked |
| A patch named “Fridge” | Another is paired as “fridge ” | Refused: that name is taken. The same code then works for “Counter” |
| “Always” was given to Fridge | Fridge is removed and paired again | It asks again, and the old entry is gone |
| A private answer is on the page | Two more messages arrive | The private answer is still there until Done |
| The family language is Hindi | Somebody asks in Marathi, then in English | The replies are in Marathi, then in English |
| The home's number is set | “Fire in the kitchen” | An instant reply with that number, in the language spoken |
| No number is set | The same words | “Call your local emergency number now.” No number is given |
| The settings cannot be read | The same words | The same reply as with no number, just as fast |
| A shop price was read in this request | Homie reads the shared list, then wants to send it to the shop | Reading does not ask. Sending asks |

## Not included

- Alerting other phones, or calling anybody, in an emergency.
- One yes that covers several steps.
- Languages beyond English, Hindi and Marathi for Homie's fixed sentences. The model may reply in others.
- Renaming a patch that is already paired.

## Privacy and safety

- A patch name appears only on phones of the same home that may already see the approval. The words
  that were said are not added to the card.
- Private answers are never stored on the phone. Anybody holding an open page can read one until Done.
- R7 rests on a rule that does not change: anything read still needs a yes before it leaves the home.
  Text from outside can never turn a read into a send.
- Emergency words can be misheard. The reply is only advice to call, so a false alarm costs one sentence.
- The country and number are home settings. Only an admin can change them.

## Questions for the owner

None open. Decided by the owner on 1 January 2027: patch name and not room; no duplicate names at
setup; private answers stay until dismissed; replies follow how the person talks; emergency details
come from the setup and the environment; no yes for the home's own list; “always” ends when a patch is
paired again.

## How we'll know

A live server with two patches in one room, two phone pages and two homes runs every example above in
English, Hindi and Marathi, and again after a restart. Tests try to send a list out after outside text,
reuse an ended “always”, pair a duplicate name at the same moment, and describe an emergency with the
model and the settings store unavailable. A person has to try the replies by voice on a real patch.
