# patch

One firmware source for all four devices. A patch listens, shows and senses. It never decides.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 90% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

## Owns

- Talking to the hardware
- Finding out which parts are working
- What still works without the harness

## Must never

- Decide what a request means
- Store private words after sending them
- Listen without the talk control being held
- Have separate source code for each device

## Boundaries

- **May use:** [contracts/generated](../contracts/generated/SPEC.md)
- **Used by:** nothing
- **What others see:** The messages in contracts.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| PAT-1 | The same source runs on all four devices. Only the board file differs. | Build and start it with each board file |
| PAT-2 | Nothing is recorded unless the talk control is held. | Watch the microphone line in every state |
| PAT-3 | A patch keeps nothing said after it has been sent or dropped. | Search memory and storage after a request |
| PAT-4 | A patch never lays out Marathi or Hindi text itself. It shows the picture it is sent. | Search the build for a text engine; send words with no picture |

## When things go wrong

| If | Then |
|---|---|
| The harness can’t be reached | Say so. Keep the clock, volume, mute, running timers and the last list |

## Testing

Logic runs on a normal computer in every check. Real boards run nightly on the test bench.

## Folders inside

| Folder | For | Level |
|---|---|---|
| [boards](boards/SPEC.md) | Which pin goes where, one file for each device. | Physical |
| [parts](parts/SPEC.md) | Talks to each microphone, screen, speaker, scale, button and light. | Standard |
| [link](link/SPEC.md) | The protected connection to the harness, including pairing and updates. | Critical |
| [setup](setup/SPEC.md) | Works out what the patch is from its hardware and tells the harness. | Standard |
| [shell](shell/SPEC.md) | What the person feels at the patch: hold to talk, lights, sounds, and what works offline. | Standard |

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
