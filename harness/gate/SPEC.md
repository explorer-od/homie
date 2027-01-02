# harness/gate

The only part that says yes, no or ask first.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (allowlist gate, single-use approvals, fail-closed missing facts; each decision is built from one read of the item and names that version's digest; a yes or an ask for a version replaced while the gate was deciding becomes a no with reason changed_item, and an approval is checked against the version read) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- The rules for what is allowed, for whom and where
- Approvals: who may give them, for exactly what, until when
- Asking first when an ability could send something out of the home or names a receiver, or is an outside tool that doesn't state whose information it uses, whether it changes something, whether anything leaves and whether a change can be undone (GATE-2)

## Must never

- Store anything itself
- Call an AI model
- Be skipped by any other part
- Use the time or a random number without being given it

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/registry](../registry/SPEC.md), [harness/records](../records/SPEC.md)
- **Used by:** [harness/runner](../runner/SPEC.md), [harness/app](../app/SPEC.md)
- **What others see:** decide(who, where, ability, facts) → yes, no, or ask, with a reason; offers(person, request, asked_from) → the lengths of yes they may give; widen(request, asked_from, answer) → the wider yes, or none

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| GATE-1 | Equipment, gas, locks and money are always refused. | Every caller, patch and item setting, including approved ones |
| GATE-2 | Anything not listed as allowed is refused. | Random combinations, including values that don’t exist yet |
| GATE-3 | Something private asked at a shared patch goes to that person’s phone, unless they shared that one answer. A patch set as theirs may save it but never reads it back. | Every private ability at every patch: shared, shared until yesterday, and set as theirs |
| GATE-4 | An approval covers one exact payload, one receiver, once, before it runs out. A wider yes covers one ability of one installed item version, to one verified receiver, from one patch, until it ends or is stopped. | Change one letter, reuse it, let it expire, use it from another home |
| GATE-5 | After reading outside text, any change needs a person’s yes. | Web page, MCP answer and agent answer that contain orders |
| GATE-6 | No soul file, item, model or message can widen a permission. Only the admin for a shared patch, or a person for their own, gives a wider yes or keeps one giving; never after outside text or for another’s private things. | Each one asking for more than it has |
| GATE-7 | Identical verified inputs, policy revision, grants, approval state and supplied time always give the same decision. | Run each decision twice and compare |

A change an outside tool makes is asked about when Homie cannot take it back itself, whatever the item claims (GATE-2). The one exception is the admin's choice, kept by
the registry, for a change that stays at home, can be undone and involves nothing private.

A wider yes names no home. Whoever keeps them hands the gate only the asking home's, with who owns the patch.

## When things go wrong

| If | Then |
|---|---|
| Any doubt, missing fact or error | Refuse |

## Testing

The complete decision table, random combinations, and the tricks in tests/tricks.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.

## Environment selection (GATE-2, 015 R1 and R3)

`select_binding` takes current server facts for one job and one setting. The server
supplies membership references from verified phone access and current assignments.
An empty membership is the family. Candidate references carry home and scope.
An absent preference means inherit. A present but unavailable destination means stop.
Ask when there is no preference. A selected binding still needs the normal action gate.
This function is tested in isolation. Phone and server routing remain in 015 T05.
