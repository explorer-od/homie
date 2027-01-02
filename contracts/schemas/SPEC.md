# contracts/schemas

The formats themselves, as JSON Schema files.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (13 formats) |

The rules of [contracts](../SPEC.md) apply here too.

## Owns

- One schema file for each format, such as homie.item/1

- An ability's facts (whose information, whether it changes something, whether anything leaves the home and to whom, whether it can be undone). A fact left unstated is treated as unknown
- homie.approval/1: one action a person is asked to approve, with the exact details, their answer, and optional duration/claim fields (`offers`, `lasts`, `until`, `claim`)
- homie.grant/1: one wider yes bound to a patch, installed item digest, resolved target digest, ability, receiver, giver, timestamps, and stop flag

- homie.preferences/1 contains a revision and preferred references only. A server authenticates the scope and rejects unknown edit fields before applying a change. Conversation and question references on requests and answers are optional and carry no authority.

- homie.talk/1 and homie.sound/1: the start and end of one recording or spoken reply. The sound itself is 16 kHz, 16 bit, one channel, in binary messages of at most 8 KB
- homie.picture/1: the size of one picture. Its dots follow in binary messages
- homie.patch-settings/1: everything an admin chose for one patch, always complete. Its files are named `patch_settings`, because Python can't import a name with a hyphen

## Must never

- Contain generated code
- Describe how something is done

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** [contracts/examples](../examples/SPEC.md), [contracts/generated](../generated/SPEC.md)
- **What others see:** Files named <format>.schema.json

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| SCH-1 | Every field has a plain description and a limit on size or range. | Walk each schema and fail on a missing description, maxLength, maxItems or range |
| SCH-2 | A schema never has a field that lets a request choose its own home, person or permission. | Search request formats for home, actor and grant fields |

## Testing

Schema checks only.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
