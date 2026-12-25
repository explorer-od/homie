# .github

What runs when, who reviews and how a release is authorized.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of executable lines and 90% of eligible mutations, plus workflow fixtures |
| Who approves a change | Another agent, and the owner |
| State | Built, not verified on GitHub |

## Owns

Workflows calling tools, approval routing and the pull request form.

## Must never

- Implement a second copy of a check.
- Give untrusted code secrets, write permission or a persistent runner.
- Run an external action without an approved immutable revision.

## Boundaries

- **May use:** [tools](../tools/SPEC.md)
- **Used by:** nothing
- **What others see:** all-checks

## Rules

| Rule | Required behavior | Negative fixture |
|---|---|---|
| GIT-1 | all-checks accepts only the full expected set for the exact integration revision. | Omit, skip, cancel or fail one required check. |
| GIT-2 | Pull request jobs have read-only source and no privileged credentials. | Inspect permissions, untrusted checkout and artifact handling. |
| GIT-3 | Actual protection matches the approved policy. | Simulate settings drift and require a merge hold. |

## Testing

Run bad fixtures from the trusted base and rehearse the [integration sequence](../docs/HOW-WE-WORK.md#merging-and-releasing).

## Changing this file

Append permanent rule IDs. Mark withdrawn IDs and record the decision.
