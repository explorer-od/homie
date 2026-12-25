---
id: 003
title: One agent loop across patches, skills and connections
status: draft
owner_approved:
folders: [contracts, harness, items, patch, app, tests, docs, specs]
contracts: adds event, proposal, configuration change and run progress alongside existing request and answer
risk: Critical
---
# 003 · One agent loop across patches, skills and connections

## Why

“Remind me when I leave without my bag.” A person should be able to teach Homie this routine by speaking,
pointing out a tag and trying it once. When the patch moves, the battery dies or plans change, Homie should
explain what it knows and let the person correct it.

[Auto setup](../../docs/PATCH-SETUP.md) · [Household scenarios and diagrams](../../docs/AGENT-LOOP.md) · [Review the proposed decision](../../docs/decisions/0016-agent-loop.md)

## What will be true afterwards

- **R1** Require a signed-in household owner’s phone to pair any patch before accepting its events. Bind each input to that source and home. Distinguish a person's request, a reading, a schedule and a provider response. Suppress duplicates, stale evidence and feedback from Homie's own effects.
- **R2** Discover the patch's declared parts, actual working parts, placement and audience. Re-evaluate them before acting or delivering. Offer a usable alternative on failure.
- **R3** Every household setting available to a person has a common typed change, preview, confirmation, history and recovery path. Any suitable input can start or continue it. Support inspection, correction, testing, disabling and removal through the same conversation.
- **R4** Keep identity, permissions, physical capture limits and policy independent of input method. A shared patch can propose a private change. All authentication, pairing, access grants and action approvals happen on the phone. A paired patch gets only the common abilities explicitly enabled there. A time-limited phone grant scopes personal context, tools, skills and connections to a person, patch and purpose. Revoke on the phone and recheck before every use.
- **R5** Select relevant context by person, home, room, audience, purpose, provenance and age. Apply optional patch preferences from `soul.md`. Explain the supporting facts and let people correct or forget them.
- **R6** Use a known command locally or ask a replaceable planner for typed steps, a question, a final answer or a stop. Check every proposed step against currently available abilities and permissions. Verify effects before reporting success.
- **R7** Run independent steps concurrently and dependent steps in order. Bound work and serialize conflicting changes across runs. A waiting approval releases execution capacity. Report partial outcomes.
- **R8** Accept new work, corrections, status questions and cancellation while busy. Persist progress, invalidate affected decisions and reconcile late effects. Resume only eligible work after restart.
- **R9** Bind a skill to a local ability, reviewed API adapter or selected MCP tools through configuration. Apply the same limits to nested tools. Switching a provider requires renewed review of access and effects.
- **R10** Persist receipts and audit outcomes separately from diagnostic traces. Limit data collection, retention and disclosure. Provide scoped undo or explain irreversibility before acting.
- **R11** Preserve the existing single-request journey and its one terminal answer. Offer progress and private confirmations on the authenticated phone.
- **R12** The main harness derives settings from a phone-paired patch’s inventory, current health, user goals and profile. Explain what works, what needs another endpoint and what remains unavailable. Keep reasoning, provider credentials and skill bindings on the server.
- **R13** Accept profile instructions from any supported input or reviewed source. Normalize them to the same editable preview. Treat imported instructions as untrusted data and keep the last approved version when the source changes.
- **R14** Apply minimal versioned settings to each patch, verify results and reconcile lost acknowledgements. Adapt automatically within approved limits. Require phone authorization for new access. Recover from incompatible updates and offer a trial request.

## Examples

| Given | When | Then |
|---|---|---|
| A phone-paired tag and a personal phone | “Warn me on workdays,” then a tap identifies the tag | Preview the schedule, evidence and recipient on the phone. Test with simulated readings before enabling |
| A guest and a shared speaker | “Read everyone's reminders” | Refuse without disclosing whose records exist |
| A slow cart update | The connection breaks after dispatch | Mark the result unknown, check the cart and avoid a second blind write |

## Not included

No equipment control, payments, order placement, arbitrary code installation by voice or automatic activation of ambient capture.
Live provider pilots and hands-free capture require their own evidence and decisions.

## Privacy and safety

Follow the [constitution](../../CONSTITUTION.md). Exact outgoing content needs one approval per disclosure,
including remote inference. A room name, voice match, sensor reading or profile cannot grant authority.

## Questions for the owner

Should the first trial use a typed stand-in plus a simulated sensor and local model responses? This exercises
interruptions and setup while the separate microphone policy is under review.

## How we'll know

Pass the [acceptance scenarios](../../docs/AGENT-LOOP.md#acceptance-scenarios) across two differently configured
homes and two people in one home. Demonstrate an additional patch and provider through registration alone.
Record simulated results separately from live model, human, hardware and provider trials.
