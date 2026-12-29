---
id: 015
title: Family defaults and personal settings on the same patch
status: approved
owner_approved: 2026-12-29
folders: [contracts, harness, app, items, tests, docs, specs, .tellback]
contracts: additive settings, authenticated conversation references and clarification replies
risk: Critical
---
# 015 · Family defaults and personal settings on the same patch

## Why

“Shampoo is over.” A family might want a shared list. A signed-in member might prefer a
personal cart and a different language. Neither should need to configure the kitchen twice.
Build on [006](../006-permissions-and-phone-page/spec.md) for phone consent and claiming.

## What will be true afterwards

- **R1** A paired shared patch starts in its own family environment. A person enters their
  own environment by paired phone for the specified job or bounded conversation. Default to
  one job. Other jobs on the patch stay shared. Names, voices and patch messages cannot
  select a person. An unassigned personal patch stays unavailable. A personal patch requires
  its assigned person's authentication for personal access.
- **R2** Family admins configure family defaults. Each member configures only their own
  overrides. Support inspecting, changing and resetting language, list or cart preference,
  connection references, skills, preferred working outputs and session duration within policy.
  Use paired phone confirmation for changes proposed by voice. Show effective values and
  their sources. Validate the whole edit and its revision, save atomically in encrypted
  storage, preserve the previous version on failure and isolate homes and member identities.
  Old homes open with shared defaults. Reusing a removed member's name grants nothing.
- **R3** Filter resources by current permission before applying preferences. Retain permitted
  shared resources. Explicit permitted destinations win, then personal preferences, then
  family defaults. A disabled resource stays disabled. A missing, revoked or ambiguous
  account requires clarification or setup. Never silently switch accounts. Settings cannot
  grant access, widen consent or override a denial. Keep vendor details out of core.
- **R4** When intent, destination, product or quantity is unclear, ask only what is missing.
  Keep the same job and originating patch. Use working audio, screen or both as available.
  Recheck parts on delivery. With no suitable output, hold until expiry or cancel. Never
  broadcast elsewhere. After a phone claim, continue privately there under 006 R8.
  Bind replies to a current question and reject stale, duplicate or unrelated replies.
- **R5** Recheck membership, scope, destination and permissions before each disclosure,
  effect and delivery. Expiry, revocation, logout, restart or loss of assignment stops
  personal access. A pending personal job never becomes a shared one. Cancel stops new work.
  Record scoped trace, decision and outcome without words, secrets or account details.
- **R6** For the first cart connection use Swiggy Instamart via a reviewed MCP binding.
  Keep list operations local. Show exact outbound data and obtain phone consent before
  sending. Require a fresh phone approval of account, destination, product, pack, quantity,
  price and resulting cart before a write. Recheck the cart and approval, preserve other
  items, verify by readback and reconcile uncertain writes without blind retries. Refuse
  unsafe replacements. Explain undo limits. Never order, pay or operate equipment.
- **R7** Use the existing four stand-ins as patch proxies over real pairing and WebSocket
  transport with the actual server, phone interface and encrypted store. Interleave two
  homes and two members in one home. Use a local synthetic MCP service for repeatable
  tests. Distinguish simulated hardware and provider results from live evidence.
- **R8** Publish rule IDs, test tags, component and scenario metadata with each change.
  Tellback replays actual tests. Show missing evidence and compare baseline and head.
  Exercise allowed, denied, interrupted, concurrent, repeated and recovery paths. Require
  the full Docker suite and line and branch checks. Report skips and surviving mutations.
  Never count an unexecuted tag as proof.

## Examples

| Given | When | Then |
|---|---|---|
| Family list, personal cart | A member signs in and asks for the family list | Use the permitted shared list in their language |
| No preference | Someone says “Shampoo is over” in the bathroom | Ask list or cart by voice before acting |
| Another member on the same kitchen patch | They answer a claimed question | No disclosure or cart change |
| A disconnected speaker | A public question is ready on the kitchen patch | Show it on the working screen |
| A timed out write | A duplicate reply arrives after restart | Reconcile the original operation without a second addition |

## Not included

Physical speech quality, new memory storage, arbitrary automation and new providers have
separate scopes. No new dependency or live purchase. A live cart trial needs a consenting
account holder and verified provider support.

## Privacy and safety

Only the phone handles authentication. No phone token on a patch. Carry references to
credentials only. Erase settings with their owner. Never share one person's private
context with other users, the family admin, shared outputs or test reports.

## Questions for the owner

None outstanding for this scope.

## How we'll know

Replay the examples with the proxies in Docker, disconnect and restart between steps,
compare actual outputs, audit events and provider call counts, and inspect Tellback's
rule coverage alongside the full suite. The live connection needs separate readback evidence.
