# Teach Homie once, use it across rooms

**Proposed design for [003](../specs/003-agent-loop/spec.md).** The examples describe desired behaviour.
[002](../specs/002-first-slice/spec.md) covers a typed request and a list. Personal sessions, concurrent workflows
and the learning examples below still need implementation and trials.

A household owner pairs a kitchen patch on their phone and enables shared timers and the grocery list.
Anyone there can say “add milk”. “What’s my first meeting?” opens a private handoff.
The person's phone authenticates them and shows exactly what the patch is asking to do. By default the
answer appears on that phone. The next person at the counter still gets only the shared tools.

[Trust](#who-can-use-what) · [Auto setup](PATCH-SETUP.md) · [Teach](#teach-a-routine) · [Context](#how-a-patch-adapts) · [Execution](#one-loop-many-requests) · [Examples](#household-scenarios) · [Proof](#acceptance-scenarios)

## Who can use what

All human authentication happens on a signed-in personal phone. A spare phone running as a patch has patch
authority. The harness verifies machine credentials on every request. A device claiming a room or a person
in its message cannot choose its own scope.

```mermaid
flowchart TD
  U[Unpaired patch] -->|Owner verifies device and pairing challenge on phone| C[Paired with explicit common setup]
  C -->|Common request| H[Use shared abilities]
  C -->|Personal intent| Q[Offer private handoff]
  Q -->|Person opens request and authenticates on phone| P[Scoped personal run]
  Q -->|Decline or timeout| C
  P -->|Finish, expiry or phone revocation| C
  P -->|Private answer| F[Person's phone]
  C -->|Owner removes device| U
  P -->|Owner removes device| U
```

The personal branch belongs to **one run**. The patch stays in common mode alongside it.
A pending handoff carries an opaque short-lived reference. The person selects the matching patch and
request in their app. Avoid broadcasting prompts to all household phones. Rate-limit requests and let
the phone dismiss or block them. A sensitive request can begin directly on the phone.

| Scope | Available context | What the planner can discover and use | Where results go |
|---|---|---|---|
| Unpaired or removed | Pairing challenge only | No home discovery, readings, history or actions | Local pairing indicator |
| Paired, common | Approved room facts, common preferences and named shared records | Owner-selected abilities such as shared list add or a timer. Start with an empty set | Permitted common outputs |
| Personal run | Common facts plus the minimum personal facts approved for this task | Only granted skill actions, tools and account bindings for this person, patch and purpose | Private phone by default |
| Phone administration | Settings within the signed-in person's role | Manage own preferences and grants. Household owners manage shared setup and devices | Phone only |

**Pairing.** The phone signs in, verifies the device using a short-lived one-use challenge bound to the
device key and home, previews placement, inputs and shared abilities, then authorizes enrollment.
Use a QR code, NFC or a matching code to identify the device. A screenless device needs a verifiable
physical identifier or a supported proof of possession. Reject unverifiable discovery. Consume the
challenge and register the device atomically. A removed device needs fresh enrollment.

**Common work.** The owner chooses specific actions and resources per patch. For example, allow additions
to a shared grocery list while restricting reading, deletion and external sharing. A shared integration
uses an explicitly shared account and a narrow tool set. A private credential never supplies the fallback.
Common local work continues when the phone is away if the harness can verify the current patch grant.
A phone is required for every new authentication, permission change or approval. External sends retain
the [one-use disclosure rule](../CONSTITUTION.md), including common MCP calls and remote model inputs.

**Personal work.** The phone displays the patch, purpose, facts, tools, account, audience and expiry.
Default to one request and its approved steps. Bind the run to the signed-in person and initiating
phone session. Further sensitive instructions, answers to private questions and scope changes come
from that phone. A new voice in the room cannot continue the private thread. A person may release
one exact answer to a named patch from the phone after checking the audience. Recheck before playback.

**Recompute access** before context retrieval, tool discovery, model submission, dispatch, resume and delivery.
Intersect enabled abilities, current grants, requested purpose, resource scope and working parts.
Apply fixed prohibitions first. Scope search indexes, model history, caches, receipts and queued notifications
by home, principal and grant revision. Hide private tool names and account existence from common requests.
A grant for one skill exposes only its permitted operations. Approval to use a calendar cannot authorize a send.

**Expiry and failure.** On sign-out, lost phone revocation, expiry, account disconnect, patch removal or
permission change, invalidate dependent work and cached context. Stop queued output, reconcile pending
effects privately and discard stale proposals. Never downgrade a personal request to a shared one.
If the harness cannot check the grant, pause private work. Account recovery requires renewed authentication
on a phone. Device possession, proximity, faces, voiceprints and gestures supply no recovery shortcut.

[Follow the initial setup from pairing to the first request](PATCH-SETUP.md) for three different sensor inventories.

## Teach a routine

“On workdays, remind me if I leave without this bag.”

| Turn | What the person does | What Homie resolves |
|---|---|---|
| Start | Speaks at the entryway | Prepare a temporary draft. Ask which bag if several are present |
| Identify | Taps the enrolled tag or selects its picture on the phone | Bind the tag reference. A tap picks an object, the phone authenticates the person |
| Refine | “Weekdays after eight, except holidays” | Clarify time zone, departure window, holiday source and recipient. Offer weekdays alone if calendar access is declined |
| Try | “Show me what would have happened” | Replay synthetic departure, missing tag and dead battery. Preview a single private alert |
| Confirm | Reviews the change on the phone | Show trigger, data used, destination, schedule, retention and rollback. Save only the approved version |
| Maintain | “Pause this until Monday”, “Why did you remind me?” or “Forget this tag” | Resolve the intended routine, show evidence privately, preview the change and remove dependent access when forgotten |

### One configuration path

Voice, text, a switch, a gesture, a scan or a supported sensor sequence can supply fields of the same draft.
The interaction can move between patches and the phone by explicit handoff. Rich input can describe a rule.
A binary switch can select among announced choices. A passive reading can fill an example or trigger an
existing rule. Ask for missing meaning. Never interpret silence or ambient motion as acceptance.

| Configurable by the appropriate person | Examples | Confirmation |
|---|---|---|
| This interaction | Language, shorter answer, repeat, quiet response | Apply in the current permitted scope |
| Patch and room | Name, location, available outputs, quiet hours, shared skills, activation preference | Owner's phone for persistent shared changes |
| Personal preferences | Preferred pack size, dietary preferences, accessibility, private destinations | Person's phone for saving or forgetting |
| Workflow | Trigger, conditions, time window, steps, exceptions, cooldown and recipient | Test with examples, then review on phone |
| Connection | Provider, account, allowed operations, limits and revocation | Phone handles sign-in, authorization and secrets |

Installed items describe field type, required values, choices, units, valid range, scope, sensitivity,
defaults and dependencies. Use those definitions for spoken prompts and app forms. Offer a ready-made
bundle with a preview, then let people change individual settings. A missing required part disables
only the affected ability. Fixed policy, executable code and secret material stay outside conversational edits.

Example draft after the person corrects “every day” to “weekdays”. Identifiers are synthetic.
The harness supplies scope and versions. The model proposes editable values only.

```json
{
  "change": "edit-routine",
  "target": "routine-7",
  "base_version": 4,
  "changes": {
    "days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
    "start": "08:00",
    "zone": "Asia/Kolkata",
    "tag": "tag-2",
    "delivery": "own-phone"
  },
  "state": "preview"
}
```

Validate against the installed schema, simulate effects and show the exact diff. Tie phone confirmation
to the diff, target, version and expiry. Compare and save in one transaction with an audit record and
receipt. Two edits from version 4 cannot both win. Rebuild the losing preview against version 5.
Undo restores compatible fields through a fresh check. It cannot restore revoked permissions or erased data.

## How a patch adapts

Use three separate sources of context. The owner sets placement and audience. The patch reports supported
parts and recent health. The harness selects authorized facts with source, timestamp, expiry and confidence.
The intersection determines useful behaviour. A room label alone never guarantees privacy.

| Change | Adaptation |
|---|---|
| A kitchen display moves to a bedroom | Ask the owner to confirm placement. Suspend location-specific routines while uncertain. Keep shared privacy defaults |
| Shower noise obscures a word | Ask one short clarifying question or send a draft to the phone. Never guess the product or quantity |
| Screen fails during a recipe | Read the current public step through a working speaker. Keep personal dietary notes private |
| Speaker fails or a person prefers silence | Use visible text, a configured light pattern or a phone haptic. A light reports status only |
| A sensor is stale, drifting or disagrees with another | Treat it as unknown, expose age and battery status, and suggest a check instead of asserting an absence |
| A new sensor reports an unfamiliar unit | Validate its schema and units before offering dependent skills. Quarantine incompatible readings |

An optional patch profile in `soul.md` can say “Use short Marathi prompts. At night prefer a gentle light.”
Convert supported preferences into a preview. Treat remaining prose as style guidance only. Use the explicit
request first, then applicable person, patch and home defaults, within policy and actual capabilities.
A profile cannot load code, grant a tool or access another person's memory. Remove it to return to defaults.

Keep observations temporary by default. A correction such as “that was my guest's shampoo” applies now.
Ask on the phone before storing a lasting preference. Show source, visibility and deletion controls.
Forget removes derived facts and cached copies and disables dependent rules until repaired. Keep only
minimal audit metadata required by the retention policy.

**Capture is a separate decision.** [PAT-2](../patch/SPEC.md) currently requires holding the talk control.
Model hands-free interactions with synthetic events first. A future opt-in needs owner authorization on
the phone, a visible or accessible capture signal, local activation where supported, a bounded listening
window, a dependable mute and a way to stop. Disable capture when its required indicator fails.

## One loop, many requests

```mermaid
flowchart TD
  E[Input or callback] -->|Verify source and deduplicate| R{Which run?}
  R -->|New work| C[Select scoped context and abilities]
  R -->|Authorized correction| V[Revise affected steps]
  V -->|Recheck scope| C
  C -->|Known command or model| P{Typed proposal}
  P -->|Ask| W[Persist wait and release worker]
  W -->|Authorized response| E
  P -->|Steps| D[Validate dependencies and limits]
  D -->|Ready steps| G{Gate per action}
  G -->|Phone approval needed| W
  G -->|Denied| B[Block affected branch]
  G -->|Allowed| X[Execute and verify]
  X -->|Scoped observations| C
  B -->|Partial result| C
  P -->|Finish or stop| F[Check receipts and current audience]
  F -->|Permitted output| A[Deliver summary]
```

The app runtime owns the loop and uses existing folder boundaries. Keep the first implementation in one
Python process with durable records. A new queue service needs measured demand.

| Owner | Input → output | Invariant |
|---|---|---|
| Front door | Paired message or authenticated phone event → verified caller | Derive home and authority from credentials |
| Registry and records | Caller, task and working parts → scoped abilities and facts | Filter before presenting to a model |
| Planner | Goal, facts, tool schemas and bounded observations → call, workflow, ask, finish or stop | One proposal per turn. Arguments are data |
| App runtime | Proposal → validated dependency graph and ready work | Own revisions, cancellation, joins and budgets |
| Gate | Current caller, operation and destination → allow, deny or ask phone | Recheck at dispatch, including nested calls |
| Runner and adapters | Approved operation → observation, receipt or uncertain outcome | Enforce the exact binding and arguments |
| Delivery | Verified result and current audience → suitable response | Recheck privacy after handoff and before output |

A known command becomes one step. A language model handles open-ended planning through the same proposal
interface. Substitute recorded responses for repeatable tests. A model or ADK adapter can propose actions.
Only the runner holds execution bindings. A remote inference request discloses its prompt and selected context.
If exact content cannot be approved on the phone, use an authorized local path or explain the limitation.
This makes local inference valuable for multi-turn private work.

### One request in motion

“Find my usual shampoo under ₹500, add it to my cart and check my calendar.”
The phone authenticates the person. Each outgoing disclosure has its own phone approval.
The timeline assumes approvals for the necessary reads. Search results and app messages are untrusted data.

```mermaid
flowchart LR
  A[Personal request] -->|A| B[Usual pack]
  A -->|B| C[Read cart]
  A -->|C| D[Read calendar]
  B -->|Exact product| E[Search stock]
  C -->|Cart version| F{Check price and contents}
  E -->|Pack and price| F
  F -->|Over limit| H[Ask privately]
  F -->|Within limit| I[Phone previews exact change]
  I -->|Fresh approval| J[Update then read back]
  J -->|Verified result| K[Private summary]
  D -->|Independent outcome| K
  H -->|Unresolved item| K
```

| Event | What runs or changes |
|---|---|
| The calendar finishes first | Deliver its private result if useful. Keep shopping active |
| “Also start a timer” at the patch | Start a separate common run if enabled. Reserve capacity for new input |
| “Keep it under ₹350” on the authenticated phone | Increment the shopping revision. Reuse fresh prices, invalidate the old preview and reject a late ₹420 approval |
| “Cancel that” with two plausible tasks | Pause plausible changes in the caller's scope and clarify using only visible task names. A shared speaker cannot cancel private work |
| The phone revokes access after a cart write was sent | Drop queued work, mark the outcome uncertain and retain the receipt reference. Read back only with current authority. Ask the person to reconnect if necessary |

**Scheduling.** Validate unique IDs, typed references, dependencies, cycles, required and optional outputs
before dispatch. Start with six planning turns, 16 total steps including nested work and three simultaneous
calls per home. These are trial limits. Bound elapsed time, retries and model cost separately. Waiting for a
person releases the worker while the expiry keeps running. Serialize conflicting writes by trusted resource key.
Use fair scheduling across runs and keep cancellation responsive. A failed dependency blocks its descendants.
Optional failures become explicit results. Stop repeated proposals with no progress.

**Durability.** Persist run ID, principal reference, scope revision, plan revision, deadline and step states.
Atomically claim ready steps. Record intent and consume a single-use approval before dispatch. Bind each
operation ID to immutable arguments, account and destination. A retry uses the same ID. A changed effect
requires a new ID and fresh approval. Reject stale callbacks for planning, but record actual late effects.
A restart resumes eligible work within the original budget. For uncertain external writes, first obtain
authorized readback. If reconciliation is impossible, show “outcome unknown” and a manual check.
Local writes, receipts and audit facts commit together. Undo targets only the initiating person's unchanged
effect, checks permissions again and explains any irreversible part before execution.

**Observability.** Trace run, parent event, step, attempt and revision. Keep timings, decision reasons and
outcome codes in diagnostic logs. Audit changes, approvals, revocations, destination references and verification.
Exclude credentials, prompts, audio, personal content and raw tool responses. Restrict audit access and expire
records by purpose. A person can ask privately “why?” to see the rule, source age and decision behind an alert.

## Household scenarios

| Setting and request | What makes the answer useful | Failure to test |
|---|---|---|
| Fridge · “We’re out of milk” | Add once to the enabled common list. Offer the existing family chat as a separate destination | A chat reply cannot issue a command. Preview exact outgoing text on the phone |
| Kitchen · “Next step and set two timers” | Keep recipe position, label independent timers and support a spoken correction | “Stop the pasta one” leaves the other running |
| Bathroom · “Is today hair wash day?” | A private routine can use a confirmed completion and personal schedule | Steam alone cannot prove a shower. Handoff to the phone when the room is shared |
| Bathroom · “Resume my podcast” | Offer an approved media service handoff with a private preview | A guest cannot resume a private listening history |
| Nightstand · “Remember this for tomorrow” | Offer a private note with a confirmed time and quiet delivery | A missing phone cannot turn a private note into a household announcement |
| Entryway · “Did I forget my bag?” | Combine fresh tag evidence, departure and a cooldown | Dead battery or one missed reading yields uncertainty |
| Wearable · “Log my walk” | Use a scoped personal record and explain the source | Conflicting trackers require reconciliation before saving |
| Shared home · “Set this up like the kitchen” | Copy eligible common preferences after a preview | Exclude grants, accounts, personal history and unsupported parts |
| New contributor · “Use another grocery provider” | Bind the same reviewed ability to selected MCP tools or a reviewed API function | Changed schemas disable the affected binding pending review |

### First provider trial

Use the existing Instamart MCP endpoint through an owner-configured connection. Authenticate the account
on the phone. Allow selected address, search, cart read and update operations only. Keep credentials in
scoped encrypted storage. A provider without MCP can expose selected OpenAPI operations or a reviewed
function. Test both bindings against the same shopping skill. No automatic provider switch on failure.

For a whole-cart update, preview the original items, proposed quantities, pack, price and destination privately.
Recheck immediately before writing. If the provider lacks conditional writes, a concurrent edit can still be
lost. Use a controlled test cart and disclose this limitation before any trial. A changed cart requires a fresh
preview. On success verify every quantity and exactly one extra bottle. Checkout and payment stay excluded.

## Acceptance scenarios

These are proposed tests. Run each with interleaved homes and, where relevant, two people sharing a patch.

| Rules | Exercise | Observable pass condition |
|---|---|---|
| R1, R4 | Replay one enrollment concurrently, then revoke and reconnect | One durable pairing. Removed patch receives zero home data |
| R2, R4, R5 | Person A opens a private run. B asks at the same patch. Remove A's grant during output | B sees only common abilities. No leaked names, personal audio or stale results |
| R3, R10 | Create the same routine by voice, tap and phone form. Race two edits and undo | Equivalent normalized values, one winning version and a recoverable conflict |
| R1, R2, R5 | Replay stale readings, move the patch, inject an instruction in the profile and lose the speaker | No false departure or extra access. Alternate delivery respects audience |
| R6, R9 | Change the recorded observation, offer an invented tool, then disable the model | Next proposal adapts. Unknown tool never runs. Local list add still works |
| R7, R8 | Run the timeline with a slow calendar, a failed optional branch, two competing writes and a late approval | Independent timer proceeds, writes serialize, stale update count is zero |
| R7, R8, R10 | Send a cycle, exhaust budgets, cancel, then restart immediately before and after dispatch | No cycle executes. Completed steps never repeat. Uncertain outcomes stay visible |
| R9, R10 | Repeat with simulated MCP and API tools, changed schema and a timeout after write | One verified addition, existing quantities preserved, no duplicate sends or private logs |
| R12, R13 | Import identical preferences by voice, file and scan. Change the source after approval | Same effective settings. Unreviewed changes grant no access |
| R12, R14 | Report three inventories, unplug the speaker during setup, lose an acknowledgement and reconnect | Correct alternatives, one active version, no wider disclosure or repeated effect |
| R11 | Use an original typed client, then a progress-aware phone | One terminal answer per request. Progress events never masquerade as answers |

Demonstrate first with recorded model turns, synthetic devices and two local stores. Repeat with a real
model and consented Marathi, Hindi and English interactions, including noise and interrupted speech.
Measure time to acknowledge new work, turns to configure a routine, incorrect actions, missed alerts and
unnecessary prompts. Record the trigger, actual outcome and recovery for every miss before extending access.
