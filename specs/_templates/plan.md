# Plan for NNN · Title

**Spec:** specs/NNN-name/spec.md (approved on …)
**Read first:** the SPEC.md of each folder below

## Approach
Three to six sentences. Then one other way you considered, and why not.

## Applicable decisions
List accepted [decision IDs](../../docs/decisions/README.md) and revisions or explain why none apply. Identify pending approvals, evidence, affected grants and rollback. Pause affected work if a proposed choice conflicts with the approved baseline.

## Boundaries and vocabulary
Map each effect to one owning folder and rule. Name public interfaces and direct dependencies, terminology changes and conflicting instructions. Resolve contradictions before scheduling affected tasks.

## Files
| File | Create or change | Its one job |
|---|---|---|

## Between the parts
Exact names, inputs, outputs and errors of anything another task or folder will use.

## Order
Which tasks depend on which, and which can run at the same time without read/write conflicts. List contract revisions, logical resources, generated outputs, test fixtures, maximum concurrency, sponsors and budgets. Reject cycles.

## What could go wrong
Failures, limits, old data, going back to the previous version.

Not allowed in a plan: "to be decided", "handle errors properly", "add tests", or a name that no task creates.
