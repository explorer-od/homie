---
id: 016
title: Configure Homie and patches from installed capabilities
status: draft
owner_approved:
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

Approve the proposed extension boundary and evidence requirements before implementation.

## How we will know

Use the same build with an empty home, then install shopping, podcast and plant packages independently. Pair patches with different capabilities, switch users, revoke, restart and uninstall. Verify actual tool calls, displayed results and refusals across two homes. Record which devices and providers were simulated.
