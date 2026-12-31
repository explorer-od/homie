---
id: 016
title: Configure Homie and patches from installed capabilities
status: approved
owner_approved: 2026-12-31
folders: [contracts, harness, items, app, tests, specs, docs, tools, tellback]
contracts: proposes versioned capability descriptions and structured calls
risk: Critical
---
# 016 · Configure Homie and patches from installed capabilities

## Why

“Play my podcast here” should work when a member connects a player and the patch has an authorized audio destination. A contributor should be able to add plant monitoring without editing shopping, phone or runner code. Extend 009 skill enablement and 015 environment selection.

## What will be true afterwards

- **R1** A home administrator can preview, enable and remove a versioned package from the phone. Discover installed skills, local handlers, model providers, device adapters, REST and MCP tools through the existing registry and ports. Validate identifiers, protocol version, input and result schemas, dependencies and required parts before activation. On conflict show the affected capability and keep the last working configuration. Installing a new protocol requires a reviewed adapter.
- **R2** Pairing a patch discovers live inputs, outputs, supported formats and events. Recompute offers on connect, part loss, restoration, permission change and account switch. Pick authorized outputs that can carry the result. Hold sensitive answers for the authenticated phone when necessary. Prevent duplicate event effects after reconnect.
- **R3** Resolve household defaults, authenticated personal overrides, patch preferences and job settings in order. Default to family. Allow phone-authorized single-job or bounded conversation access. Store account grants encrypted per home and member, restore after restart and check the selected destination again before acting. Disconnecting one account disables only its dependent work. A revoked personal action must never fall back to family.
- **R4** Discover typed tools and preview their destinations, data, effects and reversibility on the phone. Bind consent to the reviewed endpoint, tool schema and actual arguments. Require review on material changes. Treat unclassified writes as blocked. Move demo endpoints and provider registrations into reviewed installation packages. Keep the legacy single-value adapter available during migration.
- **R5** Both phrase and agent paths use named, typed arguments. Ask for each unresolved field on the originating patch in a suitable format. Bind the reply to the exact job and field across restart. Preserve unrelated numbers and distinguish cancel, correction and a new request. Localize shared prompts through language resources. Skills own pack, brand and other domain validation.
- **R6** Route execution, retries, verification and undo through registered handlers with trusted effects. Keep authorization, spending, deadlines, audit and replay protection under harness control. Migrate collection-specific execution branches and shopping-specific approval rendering into their owners. Render trusted transaction details from the same verified data being approved. Refuse incomplete presentations.
- **R7** Allow the owner to import SOUL.md through any authorized channel. Preview changes on the phone. Resolve household, personal and patch instructions within the active scope. Keep instructions subordinate to permissions. Explain enabled and unavailable capabilities from live state without revealing private integrations.
- **R8** A user may configure a sensor trigger and a sequence of actions, including independent parallel work. Require bounded execution, cancellation, restart recovery and fresh permission checks per effect. A new request can proceed while a job waits. Route verified completion to the requesting patch subject to current privacy.
- **R9** Each extension declares requirements, tests, examples and evidence. Automated checks replay the journeys below and fail when new core changes introduce fixture-specific dispatch or bypass existing permissions. Tellback links each claim to the executed case and shows missing evidence.

## What counts as a generic extension

- **R10** For a supported protocol and effect, install a previously unseen package after startup using only its manifest, reviewed resources and authenticated configuration. The same running server and phone client handle it without source edits, new imports, rebuilds, restarts or package-specific environment variables. Another household can use a different package for the same purpose. Removing either leaves the other usable.
- **R11** Package IDs, labels, room names, prompt text, endpoint URLs and provider names have no routing or permission meaning. Resolve stable references inside the authenticated home. Two packages may expose the same tool name. If multiple permitted destinations match, use a valid explicit selection or configured default, otherwise ask. Reordering discovery cannot select a different destination.
- **R12** Extensions supply data through existing ports. A genuinely new transport, hardware driver or execution mechanism needs a separately reviewed adapter. A new shared primitive requires two unrelated working examples, a decision explaining why existing interfaces fail, a compatibility test and a rollback path. Platform invariants remain in trusted code. Packages cannot ship executable hooks through the configuration channel.

| Decision | Responsible component | Acceptance condition |
|---|---|---|
| What an action means | Skill or reviewed adapter | Package supplies named fields, validation, translations, effects and result semantics |
| Which actions are currently possible | Registry and environment resolver | Compute the intersection of enabled versions, live parts, account scope and verified authority |
| What may run | Gate and runner | Recheck at dispatch and resume, independently of model, prompt and manifest claims |
| How to present a request | Trusted delivery and phone renderer | Use supported fields and formats. Refuse approval when any material field cannot be shown |
| Which device is available | Authenticated patch and device adapter | Report capabilities and health. Reject spoofed identities and unknown privileged effects |

## Installation and change lifecycle

- **R13** Preview lists package identity, version, origin, required and optional parts, data destinations, credentials required, effects, undo limits and changes from the active version. Validate the whole dependency graph before publication. Refuse duplicate identifiers, incompatible versions, cycles, unsupported required schemas and unresolved references. Keep secrets in protected storage and pass opaque references. Bind activation to the previewed revision and authenticated scope. One of two concurrent edits wins. The other receives a conflict and a fresh preview.
- **R14** Discovery alone permits zero external action. Connections that require an outbound discovery call first obtain destination-specific consent. Activate the registry, settings and grants as one recoverable revision. On crash expose the old or fully committed revision. An identical retry returns its receipt. Reusing a request identifier with changed inputs fails. A failed update preserves the last valid configuration, but a changed remote definition stays blocked until reviewed. Rollback revalidates current permissions and never restores revoked grants.
- **R15** On disable, removal or revoked authority, withdraw offers before the next request, invalidate outstanding approvals and prevent queued or resumed effects. Reconcile already dispatched work using its original receipt and destination. Never silently replay an uncertain write. Remove unused secrets and references without deleting resources shared by other packages. Retain only the audit and recovery data permitted by the owning policy.
- **R16** A new patch starts untrusted. After phone pairing, the harness negotiates supported versions and selects eligible bundles from declared capabilities. Explain missing parts and offer a preview. Repeated announcements are idempotent. Ignore old announcements after reconnection. Losing a preferred output may change presentation within the same authorized audience. A missing required part suspends only dependent operations. Restoring it rechecks the current job, permission and expiry before resuming.
- **R17** A person can start setup by voice, text or an authorized event. Keep the draft isolated until the appropriate phone confirms it. Ask only for missing decisions and show the effective settings with their sources. Shared defaults belong to the admin and personal choices to the verified member. Session expiry drops private context before the next turn. Switching accounts invalidates pending private prompts. Patch and personality preferences can narrow options but cannot widen access.
- **R18** Every handler declares bounded inputs, results, time, concurrency and retry policy. Reject unsupported required fields before any effect. Carry a stable operation identity through clarification, approval, retries and restart. A duplicate caller can observe the outcome but cannot dispatch again. Preserve verified partial success, report uncertainty, and offer correction or undo only when available. Cancel dependent steps on refusal and let unrelated work proceed. Protect reserved budgets until actual usage or a safe upper bound is recorded.
- **R19** Existing list items, legacy tools, paired patches and saved settings retain their documented behaviour through migration. Run old and new bundles in the same home. Require an explicit adapter for each legacy representation. Keep translation at the boundary. Refuse lossy conversion and preserve unknown compatible fields on round trip. A fresh install starts without demo endpoints, fixture accounts or implicit grants.

## Worked journeys

| Start | Change | Required observation |
|---|---|---|
| A home has only a screen | Add a speaker, then lose it mid-answer | Use compatible output in the same audience and deliver once |
| Two providers offer the same action | Reverse installation order and rename both | Keep the verified selection or ask before first effect |
| A new tool expects a nested object, boolean and array | Correct one field by voice | Preserve types and unaffected fields. Invalidate consent for the old arguments |
| Shared and personal providers are connected | Switch member during approval | Refuse the old approval and hide prior private values |
| A package upgrade widens outbound data | Restart before confirmation | No new disclosure. Existing unaffected work remains available |
| A sensor repeats one event while a job waits | Deliver it again after restart | One logical job and at most one external write |
| A destination accepted a write but its response was lost | Cancel then reconnect | Reconcile first and display the verified or uncertain result |

## Examples

| Given | When | Then |
|---|---|---|
| Shared list and disconnected shop | Read the list | Local results arrive with zero shop calls |
| Two products and a date | Correct the second pack | Only the selected field changes |
| A household speaker goes offline | Ask to play music | Ask for an eligible destination or explain the gap |
| A personal account is revoked during approval | Resume the job | Zero writes and no family substitution |
| Two homes share a provider | Install a new sensor in one | Only that home receives its events |
| An imported personality asks for admin rights | Activate it | No additional rights are granted |

## Privacy and safety

Require authenticated phone consent for grants. External descriptions are untrusted data. Hide credentials and private words from logs, evidence and shared outputs. Use synthetic providers for tests. Never authorize purchases or physical hazards through configuration.

## Not included

Provider credentials, production purchases and fabrication are separate owner activities.

## Questions for the owner

The proposed scope requires phone-confirmed activation and reviewed adapters for new protocols. No additional product decisions are pending.

## How we will know

Use the same build with an empty home, then install shopping, podcast and plant packages independently. Pair patches with different capabilities, switch users, revoke, restart and uninstall. Verify actual tool calls, displayed results and refusals across two homes. Record which devices and providers were simulated.
