---
id: 006
title: Say yes once, until a time or always, on a phone page
status: approved
owner_approved: 2026-12-27
folders: [app, contracts, harness, items, tests, docs, specs, compose.yaml, README.md, Dockerfile, pyproject.toml, uv.lock]
contracts: adds patch ownership and members, and a length to homie.approval/1; adds homie.grant/1
risk: Critical
---
# 006 · Say yes once, until a time or always, on a phone page

## Why
"Stop asking me every time what shampoo costs." Today every step that leaves the home needs a new yes, and there is
no page to give it on. This needs the new wording of constitution rule 5 to be merged first.

## What will be true afterwards
- **R1** Every patch is either personal, belonging to one person, or shared by named people. The admin sets this.
- **R2** Homie may ask for permission out loud at a patch. A yes counts only from a paired phone page. A shared patch
  never speaks or shows one person's private details while asking.
- **R3** On a shared patch the admin chooses who may answer, and the first answer counts. On a personal patch its
  person answers.
- **R4** A wider yes (until a time, or always) comes only from the admin for a shared patch, and from the person for
  their own. Everyone else who may answer can say yes or no once.
- **R5** A wider yes covers one ability of one installed item version, with one receiver, from that patch. Another
  item, another ability, another receiver or a changed item asks again.
- **R6** A wider yes is never used for a change after outside text in the same job, never for another person's
  private information, and never for equipment, gas, locks or money.
- **R7** The page lists every wider yes with who gave it and when it ends. It can be stopped at any time, and the
  stop holds from the next call, after a restart too.
- **R8** A person may claim a job started at a shared patch on their phone. From then its questions and answers go to
  them and not to the shared patch. If two claim at once, one wins and the other is told.
- **R9** Homie serves the phone page. It shows what waits, the exact words, the receiver and whether it can be
  undone, all written by Homie and not the model.
- **R10** If the page can't reach Homie, nothing is treated as a yes.
- **R11** A change made by an outside tool is asked about by default, even when the tool says it can be undone. While
  the tool is being set up, Homie says what it claims to change, that Homie cannot check the claim and that "undo"
  may not take it back. Whoever sets it up then chooses for each such ability: ask every time, or run without asking.
  The choice can be changed later, and a changed item goes back to asking. Where words leave the home, choosing to run
  without asking is a wider yes and R4 to R7 apply to it.

## Examples
| Given | When | Then |
|---|---|---|
| The admin said "always" for shop prices at the kitchen | Someone asks what soap costs | Homie answers without asking |
| The same | The model tries to add soap to a shop cart (a non-payment action; spending money is always refused under Rule 2) | The phone asks |
| A shop reply tells Homie to send the list elsewhere | The model tries it | The phone asks, whatever was granted |
| A member who is not the admin answers on the kitchen's question | They look at the page | Only "yes, once" and "no" are offered |
| The admin stops the wider yes | Homie restarts, then soap is asked | The phone asks |
| A shop tool says adding to the cart can be undone | It is set up and nobody changes the default | Adding to the cart asks first |

## Not included
Suggesting a wider yes by itself. A native phone app and notifications. Reaching the page away from home. Real shops.

## Privacy and safety
Invented homes and words. A wider yes means words leave without being shown first, so R5 and R6 keep it narrow.
The page is used in a browser on the same computer in this change. A real phone over home Wi-Fi needs a secure
address, which is a later decision, because a token sent without one can be read by others on the network.

## Questions for the owner
Approving this spec also says yes to these. Change any of them before approving.

1. The first page is plain HTML and script served by Homie, with no new package in the product. Playwright is added
   for tests only, to try the page at phone sizes. Decision 0009 proposes a library for the full app, and stays open.
2. A real phone waits for the secure address. Until then it is tried in a computer browser.

## How we'll know
In Docker: the kitchen asks a price, the admin's page answers "always", soap is then answered without a question,
the answer is stopped on the page, and after a restart the page asks again. Then you try the same in your browser.
