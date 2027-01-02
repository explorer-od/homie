# contracts/generated

Types made from the schemas for each language.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (13 formats) |

The rules of [contracts](../SPEC.md) apply here too.

## Owns

- Python, TypeScript and C types. A format that a patch uses also has a C header with its names, limits and fixed values

## Must never

- Be edited by hand

## Boundaries

- **May use:** [contracts/schemas](../schemas/SPEC.md)
- **Used by:** [harness](../../harness/SPEC.md), [harness/ports](../../harness/ports/SPEC.md), [harness/records](../../harness/records/SPEC.md), [harness/registry](../../harness/registry/SPEC.md), [harness/gate](../../harness/gate/SPEC.md), [harness/runner](../../harness/runner/SPEC.md), [harness/planner](../../harness/planner/SPEC.md), [harness/clock](../../harness/clock/SPEC.md), [harness/delivery](../../harness/delivery/SPEC.md), [harness/front_door](../../harness/front_door/SPEC.md), [harness/adapters](../../harness/adapters/SPEC.md), [harness/app](../../harness/app/SPEC.md), [patch](../../patch/SPEC.md), [patch/link](../../patch/link/SPEC.md), [patch/setup](../../patch/setup/SPEC.md), [patch/shell](../../patch/shell/SPEC.md), [app](../../app/SPEC.md), [app/screens](../../app/screens/SPEC.md), [app/client](../../app/client/SPEC.md), [app/vault](../../app/vault/SPEC.md), [items](../../items/SPEC.md), [items/sdk](../../items/sdk/SPEC.md), [items/skills](../../items/skills/SPEC.md), [items/connections](../../items/connections/SPEC.md), [items/ai](../../items/ai/SPEC.md), [items/parts](../../items/parts/SPEC.md), [items/packs](../../items/packs/SPEC.md), [tests](../../tests/SPEC.md), [tests/journeys](../../tests/journeys/SPEC.md), [tests/tricks](../../tests/tricks/SPEC.md), [tests/recovery](../../tests/recovery/SPEC.md), [tests/speech](../../tests/speech/SPEC.md), [tests/bench](../../tests/bench/SPEC.md)
- **What others see:** The only contract code other folders import

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| GEN-1 | Generated files match the schemas exactly. | Generate again in CI and fail on any difference |

## Testing

Regenerate and compare.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
