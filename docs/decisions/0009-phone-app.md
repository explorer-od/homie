# 0009 · A Preact web app at your own web address, wrapped later

**State:** proposed · **Scope:** app, harness/front_door · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

*Revised on 25 December 2026, before approval, because [0010](0010-container-first.md) puts the harness in the cloud.*

## Collision check

Keys: app.framework, app.reach, app.packaging. The [stack](../HOW-WE-WORK.md#technical-stack) starts with no required UI library, while the older handbook names Preact. This asks the owner to settle that. TypeScript stays as in [0002](0002-go-core.md).

## Need

The family opens Homie on their own phones, at home and away. Phones allow the microphone and notifications only on a page with a trusted secure address. The approval screen must show exactly what will be sent.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| Web app with no UI library | Meets them | Not tried | Fewest packages. More hand-written code to keep five live screens in three languages right | Low |
| **Preact and Vite** | Meets them | Named in the older handbook. Not tried here | One small library. Many developers and agents know the style | Low |
| Flutter or two native apps | Meets them | Not tried | A second language or codebase | High |
| Tailscale for the address | Meets them | [Its guide](https://tailscale.com/docs/how-to/set-up-https-certificates). Not tried here | Its app on each phone. Sign-in depends on an outside company | Low |
| **Own domain name** | Meets them, at home and away | Not tried | Yearly fee. Open to the whole internet, so the front door must be strong | Low |

## Proposal

Build with Preact and Vite. Serve it from the harness at a domain name you own. No extra app is needed on the family's phones. Later, wrap the same app with Capacitor. That comes before any cloud harness holds private things, because a web page's storage can be cleared by the phone. Notifications say that something needs a yes, never the private words.

The strongest objection is that the address is open to everyone, so every check at the front door matters more. Tailscale stays available for someone who runs Homie at home and wants it hidden.

These rules were added to the draft folder contracts and the boundary map on 25 December 2026:

- App screens: a notification never contains the private words.

## Evidence required before acceptance

Try it on one iPhone and one Android phone: microphone, notification, lost connection, screen reader and 200% text, in three languages. Record how long it takes a family member to join.

## Exit and reconsideration

The address can change without changing the app. Reopen if a needed phone feature isn't available to a web app.
