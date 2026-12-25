# app

The phone app, for private things, approvals and switching abilities on.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 90% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

## Owns

- Five screens: Today, Ask, Inbox, Abilities and Home

## Must never

- Decide what is allowed
- Show a request as approved before the harness confirms
- Use a key that belongs to the home computer

## Boundaries

- **May use:** [contracts/generated](../contracts/generated/SPEC.md)
- **Used by:** nothing
- **What others see:** The harness’s front door only.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| PHN-1 | The approval screen shows the exact words and receiver that will be sent. | Compare the screen with the payload |
| PHN-2 | Everything works in Marathi, Hindi and English, and with large text. | Each screen in three languages at 200% text |
| PHN-3 | Every control has a name for screen readers and can be tapped easily. | Automatic accessibility check on each screen |

## When things go wrong

| If | Then |
|---|---|
| Offline | Show the last known state and its time. Never queue an approval |

## Testing

Browser tests at phone sizes.

## Folders inside

| Folder | For | Level |
|---|---|---|
| [screens](screens/SPEC.md) | What the person sees. | Standard |
| [client](client/SPEC.md) | Talks to the harness. | Core |
| [vault](vault/SPEC.md) | Keeps the phone’s key and private things on the phone. | Critical |

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
