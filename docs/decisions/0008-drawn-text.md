# 0008 · The harness draws the text on patch screens

**State:** proposed · **Scope:** harness/delivery, patch · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

## Collision check

Key: patch.text-rendering. The older handbook already draws Devanagari on the server, so this records and tests that choice. It supports the rule that patches only show what they are sent.

## Need

Marathi and Hindi letters join and change shape. A list that shows them wrongly is hard to read. The fridge list and the kitchen stand both need this.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| Text library on the patch (LVGL) | Fails. It doesn't join Devanagari letters | [LVGL forum](https://forum.lvgl.io/t/how-to-display-text-in-hindi-using-lvgl/14623) | Common and well known | Low |
| Full text engine on the patch | Can meet them | Not tried | More memory, and an update on every device | Medium |
| **Draw in the harness, send a picture** | Meets them | 30 phrases matched HarfBuzz in the [small trials](../TECH-STACK.md) | One place to fix | Low |

## Proposal

Draw text with [HarfBuzz from Python](https://github.com/harfbuzz/uharfbuzz) and send a picture sized for the patch's screen. Built-in pictures cover the clock, mute, low battery and lost connection. The bathroom light panel is too low for words, so it gets symbols and numbers.

The strongest objection is that a disconnected patch can't show new words. It keeps its last picture and says that it's disconnected.

These rules were added to the draft folder contracts and the boundary map on 25 December 2026:

- Delivery: Marathi and Hindi letters join correctly in every picture.
- Patch: it never lays out Marathi or Hindi text itself.

## Evidence required before acceptance

Compare a fixed list of Marathi, Hindi and mixed phrases with HarfBuzz in every check. Then have people who read both languages look at the real screens at real distances.

## Exit and reconsideration

Only delivery and the patch screen driver change. Reopen if a screen must change many times a second, or the pictures take too long to send.
