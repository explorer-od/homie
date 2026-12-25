# specs

What we are going to build and why, before it is built.

| | |
|---|---|
| Level | **Documents** |
| Proof needed | Structure, links and agreement with the code |
| Who approves a change | Another agent |
| State | Designed, not built |

## Owns

- One numbered folder for each change: spec.md, plan.md, tasks.md and notes.md
- Templates

## Must never

- Start building from a draft
- Be changed quietly after approval
- Describe how the finished system works; that belongs in each folder’s SPEC.md

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** nothing
- **What others see:** Files.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| SPC-1 | Only the owner can set a spec to approved. | Check who made that change |
| SPC-2 | Every “must” in a spec has a number and at least one task with a test. | Match the numbers |
| SPC-3 | A finished spec’s rules are in the folder SPEC.md files. | Match on closing |

## When things go wrong

| If | Then |
|---|---|
| The spec turns out to be wrong | Stop, write the problem in notes.md, ask for a changed spec |

## Testing

Structure checks.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
