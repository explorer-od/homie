# OpenHomie at a glance

These are design walkthroughs. The status view reads the underlying work records. The first planned household result is adding an item to a shared list from a phone, then undoing it safely. No household deployment is recorded here.

## What changed

| Stage | Owner or state | What happened | Why it matters | Evidence or next check |
|---|---|---|---|---|
| Shared terms | Documented | The vocabulary separates the project owner, household owner and person approving a disclosure. | Approving a new adapter cannot grant it access to someone's home. | [Read the definitions](VOCABULARY.md) |
| Code boundaries | Documented | Each mapped folder declares responsibilities, permitted dependencies, consumers and tests. | A contributor can locate the one place that owns a behavior before changing it. | [Find the responsible folder](../SPEC.md) |
| Conflict checks | Available offline | The handbook builder checks declared decision keys, rule IDs, approval flags and dependency cycles. | An inconsistent map can fail the handbook build. A reviewer still has to catch contradictory meanings. | [See how to reproduce the checks](../README.md) |
| Project status | Available offline | The local watcher refreshes the status view from the source records. | One update to the task reaches the overview. A failed build preserves the last valid view. | [See tracking rules](../specs/README.md) |
| Foundation | Design | Foundation defines repository checks, access controls and release safeguards. | Handbook validation covers documents. Product merge and release checks need separate evidence. | [Inspect foundation acceptance cases](../specs/000-foundation/spec.md) |

## What is planned

[Walk through the proposed agent loop](AGENT-LOOP.md) to see how a phone pairs a patch, how a family
shares everyday tasks and how a private request continues when someone interrupts.

| Stage | Owner or state | What happens | Why it matters | Evidence or next check |
|---|---|---|---|---|
| Speech trial | Before build | Test representative speech in Marathi, Hindi and English using a phone and consenting participants. | A poor result may change the interaction design. No trial results are recorded in this overview. | [Review the speech criteria](../tests/speech/SPEC.md) |
| Foundation | Spec 000 | Resolve the owner questions, approve the scope, then build and independently exercise the safeguards. | A deliberately bad change must be rejected before product work starts. | [Review open decisions](HOW-WE-WORK.md#decisions) |
| Shared core | Specs 001–004 | Establish message formats, replaceable interfaces, isolated records and the registry. | One household can eventually add a new skill without giving it access to another home's records. | [Inspect the build order](../specs/README.md) |
| First journey | Specs 005–011 | Connect identity, interpretation, permission, execution and delivery for one end-to-end phone request. | A real list update must survive restart, reject duplicates and report a failed save honestly. | [Follow the proposed shopping tasks](../specs/_example-shopping-list/tasks.md) |
| Room pilot | Specs 012–019 | Combine the phone interface with the first skills. Trial a spare phone as a bathroom patch after speech and privacy requirements are met. | Observe two people using it for two weeks before committing to dedicated devices or outside services. | [See dependencies and pilot conditions](../specs/README.md) |

## How a request works

| Stage | Owner or state | What happens | Why it matters | Evidence or next check |
|---|---|---|---|---|
| Ask | Phone → front door | A paired phone submits “Shampoo is over.” The front door resolves the household and caller from verified credentials. | A revoked phone gets no list access. The wording cannot choose another household. | [Inspect identity rules](../harness/front_door/SPEC.md) |
| Understand | Planner + registry | Match the phrase to an available shopping ability and propose adding shampoo. | A familiar phrase needs no model call. Ambiguity produces a question before any write. | [Inspect matching rules](../harness/planner/SPEC.md) |
| Authorize | Gate | Check the current grant for that household list, action and audience. No external message is requested. | Denial ends the operation. Drafting or sending to a group would be a separate effect with its own checks. | [Inspect permission rules](../harness/gate/SPEC.md) |
| Save | Runner + records | Execute the approved skill. Store the list change, audit result and operation receipt together in the proposed design. | A retry reuses the outcome. A full disk cannot result in a false success message. | [Inspect recovery rules](../harness/records/SPEC.md) |
| Confirm or undo | Delivery + person | Confirm the saved item to the permitted audience. An undo request passes identity and permission checks again. | Within ten minutes remove only the unchanged entry. If another person edited it, preserve their edit and ask. | [Walk through all 12 checks](HOW-WE-WORK.md#worked-example-undo) |

## How we collaborate

| Stage | Owner or state | What happens | Why it matters | Evidence or next check |
|---|---|---|---|---|
| Set intent | Human | Describe the desired outcome, an example and a failure to avoid. For undo, protect the other person's edit. | You decide what success means. No need to select implementation details. | [Read the example request](../specs/_example-shopping-list/spec.md) |
| Explain impact | Planner | Trace the affected rules, data, tests and dependencies. Show the smallest safe option and flag any remaining decision. | The owner can distinguish an ordinary list change from a change to sharing or privacy. | [Review the plan format](../specs/_templates/plan.md) |
| Decide | Project owner | Approve the exact spec revision, request a change or defer it. Clarify conflicts before affected work resumes. | No response leaves the question open. Code approval never counts as household consent. | [See who must approve](HOW-WE-WORK.md#who-must-say-yes) |
| Build and verify | Builder → reviewer | One builder owns the task. An independent reviewer checks the result against the spec, including an intervening edit and an expired receipt. | Failed evidence returns to the builder. A changed candidate requires fresh review. | [Read the review checklist](../specs/_templates/review.md) |
| Release and learn | Owner + pilot users | Review the tested artifact, remaining risks and recovery plan before signing. Observe a consenting pilot and record actual outcomes. | Stop or recover on failure. Feed unresolved problems back into a new proposal. A merge alone never proves adoption. | [Follow rollout and recovery](HOW-WE-WORK.md#merging-and-releasing) |
