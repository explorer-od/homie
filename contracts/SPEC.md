# contracts

The shared formats that every other folder follows. If two folders exchange something, its shape is written here first.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (first slice: five formats) |

## Owns

- Every message, record and item format
- Version numbers and the compatibility rule
- The JSON Schema files, which are the source of every format, and the Python, TypeScript and C types made from them

## Must never

- Hold business rules or decisions
- Depend on any other folder
- Carry a real person’s data in an example

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** nothing
- **What others see:** Schemas, examples and generated types. Nothing else is importable.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| CON-1 | A change within a major version only adds optional fields. | Compare every schema with the last release; removing, renaming or tightening a field fails |
| CON-2 | Every format has at least one valid example and three invalid ones. | List schemas and count their examples |
| CON-3 | Unknown fields are kept when a record is read and written back. | Round trip with an extra field |
| CON-4 | Only one contract change is open at a time. | The scope check refuses a second open change that touches this folder |

## When things go wrong

| If | Then |
|---|---|
| A breaking change is truly needed | Add a new major version beside the old one. Both work until every user has moved, and a spec names the removal date |

## Testing

Schema tests, example tests and a compatibility test against the last release.

## Folders inside

| Folder | For | Level |
|---|---|---|
| [schemas](schemas/SPEC.md) | The formats themselves, as JSON Schema files. | Critical |
| [examples](examples/SPEC.md) | Sample data that every folder tests against. | Critical |
| [generated](generated/SPEC.md) | Types made from the schemas for each language. | Critical |

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
