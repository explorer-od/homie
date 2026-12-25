# Contribute to OpenHomie

**Design review only.** The host and contribution checks are still proposals. You can review a scenario with synthetic data today. Public intake waits for [the publication gates](GOVERNANCE.md). A paid AI tool is never required.

## Choose the smallest contribution

| Goal | Start here | Evidence to bring |
|---|---|---|
| Improve a routine | [Packs](items/packs/SPEC.md) | A portable example, permission list, expected result, refusal and manual fallback |
| Add a provider | [SDK](items/sdk/SPEC.md) and [ports](harness/ports/SPEC.md) | Port version, fake, success and denial fixtures, timeout, reconnect, removal and rollback |
| Fix a bug | [Spec template](specs/_templates/spec.md) | Broken rule, minimal reproduction, affected versions and expected behavior |
| Change the platform | [Working model](docs/HOW-WE-WORK.md) | Alternatives, migration impact, ownership, threat boundaries and a test for each requirement |
| Improve prose | Point to the exact paragraph | Show old and proposed wording and check the links |

## First exercise

Read the [shopping example](specs/_example-shopping-list/spec.md). Follow R4 to the [undo task](specs/_example-shopping-list/tasks.md). Describe what happens when another person edits the list before undo. No device, account, cloud model or real household data is needed.

## Proposed pull request route

1. Look for a matching issue and active claim. Ask the maintainer to register a fork contribution against an approved task. A fork does not need write access upstream.
2. Work in your fork. Record the approved revision, authorized files, test command, observed result and untested cases. Keep fixtures synthetic. Never paste agent transcripts or credentials.
3. Attach the [review form](specs/_templates/review.md). A human can submit without using an agent. Maintainers arrange independent verification. Contributors disclose tools and third-party sources and remain responsible for the result.
4. Respond to review with a new revision. A maintainer retests the exact integration candidate. Approval of an extension never gives it access to a household.

Respect contributors, critique behavior, share reproducible evidence and avoid personal data. See [security reporting](SECURITY.md) before disclosing a sensitive defect.
