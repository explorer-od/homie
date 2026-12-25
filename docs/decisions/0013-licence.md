# 0013 · Apache-2.0 for software, CERN-OHL-P for hardware

**State:** proposed · **Scope:** the whole repository · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

## Collision check

Key: project.licence. No earlier record. The [governance proposal](../../GOVERNANCE.md) says none has been selected. The older handbook names these two.

## Need

Contributors and users need to know what they may do before the repo opens. Approachable means familiar terms that companies and individuals already accept.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| **Apache-2.0** | Meets them | Widely used. Includes a patent grant | Others may build closed products | High once others contribute |
| MIT | Meets them | Widely used and shorter. No explicit patent grant | Same | High |
| AGPL-3.0 | Some companies avoid it | Asks anyone offering a changed version online to share the changes | Fewer business contributors | High |

## Proposal

Use Apache-2.0 for software, CERN-OHL-P for hardware designs, and CC BY 4.0 for documents. The strongest objection is that someone could run a closed, changed version of Homie as a paid service. The owner should accept that knowingly.

This isn't legal advice.

## Evidence required before acceptance

Check the licences of every package, font, sound library, AI model and borrowed design. Confirm the choice with someone qualified before the repo opens.

## Exit and reconsideration

The choice is easy to change before the first outside contribution and hard afterwards.
