# docs

The handbook for people, and the record of decisions.

| | |
|---|---|
| Level | **Documents** |
| Proof needed | Structure, links and agreement with the code |
| Who approves a change | Another agent |
| State | Designed, not built |

## Owns

- The HTML handbook you already have
- How we work
- The interactive [walkthrough](walkthrough/SPEC.md) of the code
- Decisions, their register and reasons
- Shared vocabulary and terminology changes

## Must never

- Repeat a rule that lives in a SPEC.md; link to it
- Say something works when it is only designed

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** nothing
- **What others see:** Pages.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| DOC-1 | Every link and flow step opens. | The checks you already have: flows, contracts and links |
| DOC-2 | Every page says whether it describes a design or something built. | Look for the label |
| DOC-3 | A decision is never rewritten; a newer one replaces it. | Compare old decisions with the last release |

## Testing

Existing document checks.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
