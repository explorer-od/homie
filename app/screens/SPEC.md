# app/screens

What the person sees.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 90% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Built (English, Hindi and Marathi wording catalog, accessible screen view models, family/personal settings with source display and reset, privacy-safe notifications, a refused pairing code and a setting that cannot be saved each explained in their own words, and strict-CSP browser assets) |

The rules of [app](../SPEC.md) apply here too.

## Owns

- Screens, wording and translations

## Must never

- Call the harness directly
- Keep private data

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [app/client](../client/SPEC.md), [app/vault](../vault/SPEC.md)
- **Used by:** nothing
- **What others see:** Screens.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| SCR-1 | Every screen has a loading, empty, offline and error state. | List screens and check all four |
| SCR-2 | No text is written inside a screen; it comes from the wording files. | Scan for loose text |
| SCR-3 | A notification never contains the private words. | Send a marker word through every kind of notification |

## Testing

Pictures of each screen compared with the last approved ones.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
