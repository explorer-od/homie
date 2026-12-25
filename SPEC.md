# Repository boundary

The root owns project-wide policy, onboarding and the map of responsibilities. Keep product behavior in a mapped folder. Start with the [constitution](CONSTITUTION.md), [vocabulary](docs/VOCABULARY.md), [decision register](docs/decisions/README.md) and [agent instructions](AGENTS.md).

## Choose a folder by what changes

| Responsibility | Authoritative folder | Keep outside |
|---|---|---|
| Shared formats, examples and generated types | [contracts](contracts/SPEC.md) | Domain behavior |
| Identity, policy, execution and persisted state | [harness](harness/SPEC.md) | Provider SDKs in core and household-specific workflows |
| Personal interaction and private phone state | [app](app/SPEC.md) | Harness authorization |
| Device sensing, transport and presentation | [patch](patch/SPEC.md) | Intent selection and household decisions |
| Installable skills, connections, models, part descriptions and packs | [items](items/SPEC.md) | Direct infrastructure access |
| Physical design and measured evidence | [hardware](hardware/SPEC.md) | Firmware |
| Cross-boundary verification | [tests](tests/SPEC.md) | Unit tests of a single module |
| Executable repository checks | [tools](tools/SPEC.md) | CI credentials |
| Hosted automation and approval routing | [.github](.github/SPEC.md) | Duplicate implementations of checks |
| Proposed changes, examples and templates | [specs](specs/SPEC.md) | Current product behavior |
| Explanations, vocabulary and decision history | [docs](docs/SPEC.md) | A second copy of an enforceable product rule |

## Read from root to leaf

Open the root instructions, every applicable AGENTS.md and each mapped SPEC.md along the path. Parent safety constraints and required approvals accumulate. Each exact folder owns its direct dependency list. Child folders never inherit extra imports. A parent summary cannot grant a sibling access. Used by is the reverse inventory of May use. Neither direction authorizes runtime actions.

A new independent code boundary needs an approved scope, its own SPEC.md, a parent index entry, an updated [boundary map](tools/boundaries.json) and tests. Keep files sharing a responsibility together. Documentation groups, numbered change records and templates inherit their enclosing folder. Never create a second file called SPEC.md beside a numbered spec.md on case-insensitive systems.

## Changing a boundary

Name the owner of the behavior and the consumers. Specify public input, output, errors, side effects, forbidden access, direct dependencies, review level, permanent rule IDs and negative fixtures. Update both ends of a dependency together. Avoid cycles. If a rule must change, obtain approval for the boundary change first. No feature can use an unpublished exception.

The root is a routing document. Each mapped folder owns its local rules. When two sources disagree, use the [challenge procedure](AGENTS.md) before changing the affected behavior.
