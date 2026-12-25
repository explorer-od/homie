# harness

All of Homie’s intelligence. One program that runs on a home computer or in the cloud, as the owner chooses.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Designed, not built |

## Owns

- Every decision, memory, permission and answer
- The eight core parts, their ports and the wiring

## Must never

- Know about shopping, songs, recipes or any other use
- Contain the name of a brand, service or AI model outside adapters
- Assume it runs in the cloud, or that it runs at home

## Boundaries

- **May use:** [contracts/generated](../contracts/generated/SPEC.md)
- **Used by:** nothing
- **What others see:** The front door is the only way in.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| HAR-1 | The same tests pass with the home setup and the cloud setup. | Run every journey twice, once for each setup |
| HAR-2 | No core part mentions an item by name. | Search core folders for every id under items/ |
| HAR-3 | A request always ends with one answer, even when something breaks. | Break each port in turn and count the answers |

## When things go wrong

| If | Then |
|---|---|
| The internet drops | Known phrases, lists, timers and reminders still work when the harness is at home |

## Testing

Each part alone, then together through the front door.

## Folders inside

| Folder | For | Level |
|---|---|---|
| [ports](ports/SPEC.md) | The plugs. Each one says what the harness needs from the outside, without saying who provides it. | Core |
| [records](records/SPEC.md) | Stores everything and keeps homes and people apart. | Critical |
| [registry](registry/SPEC.md) | The list of everything Homie can do, who switched it on and exactly what it may touch. | Critical |
| [gate](gate/SPEC.md) | The only part that says yes, no or ask first. | Critical |
| [runner](runner/SPEC.md) | Runs one ability at a time in its own closed-off process. | Critical |
| [planner](planner/SPEC.md) | Works out which ability a request means. | Core |
| [clock](clock/SPEC.md) | Timers, repeating jobs and things that happen by themselves. | Core |
| [delivery](delivery/SPEC.md) | Fits the answer to the place: speech, screen, light, sound or the person’s phone. | Critical |
| [front_door](front_door/SPEC.md) | Knows which home and which phone or patch is asking, from its key. | Critical |
| [adapters](adapters/SPEC.md) | The real things behind the plugs, such as SQLite, a speech service or an MCP connection. | Standard |
| [app](app/SPEC.md) | Joins the parts into one program. | Core |

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
