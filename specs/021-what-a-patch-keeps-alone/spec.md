---
id: 021
title: What a patch keeps when it is alone
status: approved
owner_approved: 2027-01-02
folders: [contracts, patch, harness, tests, specs]
contracts: adds homie.patch-copy/1
risk: Critical
---
# 021 · What a patch keeps when it is alone

## Why

Somebody sets a timer for the rice at the kitchen patch, and then the Wi-Fi goes. The rice must not burn because
of that. Spec [020](../020-one-patch-program/spec.md) R10 already promises it, but none of its messages carries
the timers and the list to the patch. This spec adds that one message and nothing else.

## What will be true afterwards

- **R1 · A copy, not the original.** Homie's server keeps every timer and list, as today. When something changes,
  and each time a patch connects, it sends that patch a fresh copy, which replaces the last one whole. The patch
  can never change a timer or a list by itself.
- **R2 · What is in the copy.** At most 8 timers and reminders that were set at this patch, the soonest first, and
  the first 24 lines of the home's shared shopping list. If there are more, the patch says how many are missing.
- **R3 · Nothing private.** Nothing from a person's own list or notes is in the copy, also not on a personal
  patch. A reminder that belongs to one person's own space is sent without its words: the patch only says
  “a reminder is due”.
- **R4 · A timer rings on time.** Without the server the patch counts down and rings by itself, and says that it is
  alone.
- **R5 · Nothing rings twice, nothing is lost.** When the connection is back, a timer that already rang is not
  announced again. One that did not ring is announced late by the server, as today. This also holds when the
  patch restarted in between.
- **R6 · Honest after a power cut.** A patch that lost its power while alone does not know how much time has
  passed. It must say that timers may have been missed, and not show old ones as if they were running.
- **R7 · Little is stored.** The copy is only in the patch's working memory and is gone without power. Only the
  numbers of the timers that already rang are saved, without words. Removing the patch erases those too.

## Examples

| Given | When | Then |
|---|---|---|
| A 10 minute timer, and the Wi-Fi goes after 4 | 6 more minutes pass | The patch rings and says that it is alone |
| That timer rang while alone | The Wi-Fi returns | It is not announced again |
| A timer runs, the Wi-Fi goes, and somebody cancels it on the phone | Its time comes | The patch may still ring, and says that it is alone |
| The power goes while the patch is alone | It starts again, still alone | It says that timers may have been missed |
| A person's own reminder | The copy is sent to the kitchen | It has no words in it |
| The patch is asked to add milk while alone | The button is pressed | It says that it cannot reach Homie. Nothing is kept for later |

## Not included

- Setting timers or changing lists while alone. Two originals could disagree.
- Repeating reminders. Each time one is due it is an ordinary reminder.
- A clock that survives a power cut. That needs another part on the board.

## Privacy and safety

- Only the shared list and timers set at that patch reach it, over the encrypted connection to its own server.
  Nothing leaves the home and no permission changes.
- Somebody who carries the patch away finds no words on it once it has lost power.
- This is a kitchen timer and not a safety alarm. Homie never promises that it replaces one.

## Questions for the owner

None open. The owner approved the two limits in R2 and the power cut in R6 on 2 January 2027.

## How we'll know

A pretend patch in Docker sets a timer, loses its network, rings once, gets its network back and stays quiet. The
same is done with a restart in between, a cancelled timer and a full list. Later a person tries it once on the
fridge board by switching the Wi-Fi off.
