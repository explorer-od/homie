---
id: 019
title: Clear approvals, replies that follow the speaker, and details from the home's setup
status: approved
owner_approved: 2027-01-01
folders: [contracts, harness, app, items, tests, specs, docs]
contracts: adds optional patch name to homie.approval/1 and homie.grant/1; adds an optional family emergency number, and an optional one for an environment, to homie.preferences/1
risk: Critical
---
# 019 · Clear approvals, replies that follow the speaker, and details from the home's setup

## Why

“What does soap cost, and add it.” The phone asks twice, and neither card says which patch asked.
Somebody speaks Marathi and hears Hindi. “Fire in the kitchen” is answered with an American number.
These came from using Homie the way a household would.

## What will be true afterwards

- **R1 · The card names the patch.** When an approval waits on a phone, its card must show the name
  of the patch that asked, not the room, since a room can hold several patches. The server fills the
  name in from its own pairing record and overwrites any name a client sends. The name is only for
  showing: the patch's identity stays its ID. Where two patches already share a name, each card also
  shows a short number that tells them apart.
- **R2 · One name, one patch.** When somebody pairs a patch with a name another patch in that home
  already has, Homie must refuse, say that the name is taken, and leave the code usable for another
  name. Spaces at the ends and capital letters make no difference. Another home's names are never
  compared or mentioned. Patches that already share a name keep working.
- **R3 · A wider yes ends with its patch.** When a patch is removed, every “until” and “always” given
  to it must end at once and leave every open phone page of that home. The same device paired again
  starts with none. Each entry names its patch, filled in by the server, also on a phone opened later
  with no card waiting.
- **R4 · A private answer stays until dismissed.** When a private answer reaches a phone page, it must
  stay in a card of its own until the person presses Done. Later messages must not replace it. Done
  closes only that card. It is kept only on the open page and is gone after a reload or Sign Out.
- **R5 · Replies follow the speaker.** Homie must reply in the language of the words just said.
  - Mixed speech uses the language most of the words are in; when equal, the conversation's language.
  - Words that show no language, such as “ok”, keep the conversation's language, then the person's
    saved one when a key shows who they are, then the family's.
  - “Speak in Marathi” holds for that conversation, whatever language is spoken, until another such
    request or the conversation ends.
  - A new conversation starts again from these rules and carries no choice over.
- **R6 · Emergencies use the home's setup.** When a whole sentence matches an emergency phrase in an
  item, Homie must reply within 1 second without calling a model. Reading the settings gets at most
  0.5 seconds; after that the number counts as not set.
  - The number is the one set for the environment the patch is in, and otherwise the family's. One
    number covers every patch that the setting applies to.
  - When the number is missing or is not a phone number, Homie must say to call the local emergency
    number. It never guesses a number from a country, language or place.
  - Only an admin can set a number; the server refuses anyone else.
  - No number or phrase is written in the harness. Homie never says that it called anybody.
  - A sentence that only mentions or quotes an emergency does not match, and is handled as usual.
- **R7 · No yes to read your own shared list.** A read needs no yes after outside text when all of
  these hold: it is a list read, of a switched-on list of this home, stored locally, known not to be
  private, with no receiver. Nothing else changes. A private read on a shared patch stays refused
  unless shared for that answer. A missing scope, an outside action that looks like a read, every
  add, remove, change or clear, and every send keep their present rules. A valid wider yes keeps
  working.

## Examples

| Given | When | Then |
|---|---|---|
| Two patches in the kitchen, “Fridge” and “Counter” | “What does soap cost?” is said at Fridge | The card says Fridge asked |
| A patch named “Fridge” | Another is paired as “fridge ” | Refused: that name is taken. The same code then works for “Counter” |
| “Always” was given to Fridge | Fridge is removed and paired again | It asks again, and the old entry is gone |
| A private answer is on the page | Two more messages arrive | The private answer is still there until Done |
| The family language is Hindi | Somebody asks in Marathi, then in English | The replies are in Marathi, then in English |
| The family number is set | “Fire in the kitchen”, “रसोई में आग लग गई” or “स्वयंपाकघरात आग लागली” | Within 1 second, that number, in the language spoken |
| The patch's environment has its own number | The same words | The environment's number |
| Any number is set | “The news said there was a fire”, “‘आग लग गई’ वाला गाना चलाओ” or “आग लागली हे गाणे लाव” | No emergency reply |
| No number is set | The same words | “Call your local emergency number now.” No number is given |
| Reading the settings stalls or fails | The same words | The same reply as with no number, within 1 second, no model call |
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
- Emergency numbers are home settings. Only an admin can change them, and the server enforces it.

## Questions for the owner

None open. Decided by the owner on 1 January 2027: patch name and not room; no duplicate names at
setup; private answers stay until dismissed; replies follow how the person talks; emergency details
come from the setup and the environment; no yes for the home's own list; “always” ends when a patch is
paired again. After review, also on 1 January 2027: a family number that an environment can replace;
only a whole sentence sets off the emergency reply; patches that already share a name keep working,
with a short number; the narrower R7 and the measurable limits above are approved.

## How we'll know

A live server with two patches in one room, two phone pages and two homes runs every example above in
English, Hindi and Marathi, and again after a restart. Tests try to send a list out after outside text,
reuse an ended “always”, pair a duplicate name at the same moment, and describe an emergency with the
model and the settings store unavailable. A person has to try the replies by voice on a real patch.
