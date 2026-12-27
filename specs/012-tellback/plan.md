# Order of work for 012 · Tellback

**State:** revised outline to read beside [spec.md](spec.md), [method.md](method.md), and [feedback.md](feedback.md). Exact files and tests follow when spec 012 is approved.

## Approach: Python-first in-repo incubation
Incubate Tellback in `tellback/` in **Python** (using Homie's existing `uv`, Ruff, Pyright, pytest, and coverage checks) under a
temporary, expiring exception to Constitution Rule 15 (90 days or 10 PRs). This avoids 4 Rust-tooling and cross-platform binary
PRs before the design is proven on real Homie PRs, and keeps every line directly auditable by the owner.

Rewriting Layer 1 in Rust and extracting `tellback/` into its own repository are deferred to a post-v1 milestone once Tellback
meets the exit bar in [spec.md](spec.md) and needs 10,000-file scale.

| Pull request | What you get | Folders | Needs |
|---|---|---|---|
| **T00** Temp Constitution Rule 15 exception | Single-file PR adding the bounded 90-day / 10-PR incubation exception for `tellback/` | `CONSTITUTION.md` | Spec approved |
| **T01** Method, manifesto & skills | Optional AI drafting of six fields + PR body from plain human messages (to reduce onboarding struggle), inline `you:` quotes, known-weakness guidelines, and LLM bootstrap skill (deterministically verified by Tellback) | `.claude` `AGENTS.md` `docs` | T00 |
| **T02** Fixture cases & `tellback/1` schema | Small example projects + planted faults + `tellback/1` JSON schema | `tellback` | T01 |
| **T03** Layer 1: `tellback map`, `check` & SARIF (Python) | Static map (`<1s` on Homie), zero-config inference, doc/spec drift, six-field & inline-quote checks, SARIF ingestion, change-triggered adversarial checklists, `.tellback/` config, safe Critical-folder folding | `tellback` `.tellback` | T02 |
| **T04** Layer 2: Spec-mapped runtime & cross-process evidence | Log-level boundary trace adapter + `traceparent`/`X-Homie-Trace` cross-process stitching + black-box port/DB state diffs + transformation/contract checks (zero core comment edits, zero `if dev:` flags) | `tellback` | T03 |
| **T05** Strict secret redaction & export gate | Value-tracking + field-pattern `[redacted]` scrubbing (zero prefix chars) + mandatory redaction gate on `tellback export` | `tellback` | T04 |
| **T06** Layer 3: Targeted mutation, property hooks & sound test selection | Per-test `TELLBACK_REACH` + static imports locally, full-suite fallback on CI/config/port/registry changes, Hypothesis property-test hooks, `tested` vs. `mutation-proven` `Proof` | `tellback` | T05 |
| **T07** `tellback review` page, PR generator & automated reviewer integration | Review UI showing inline quotes, assumptions, SARIF, L2/L3 evidence, PR-body generation from six fields, and automated independent reviewer findings | `tellback` | T06 |
| **T08** Homie hook & CI wiring | Pre-commit L1 hook (`<1s`) and CI job, with `tools/boundaries.json` keeping `harness/*` isolated from `tellback/` | `tools` `.github` | T07 |

`tools/` and `.github/` stay separate from product code per Homie's workflow rules.

## What was measured (from earlier trials)
On a cloud machine with four cores, on 27 December 2026. "Large" is Home Assistant: 32,029 files, 21,352 of them Python.

| | Python (first trial) | v1 Goal (Homie, ~222 files) | Rust (reading only, deferred) |
|---|---|---|---|
| Homie, full L1 check | 0.8 to 1.1 s | Under 1 s | 0.08 s |
| Homie, review page without tests | 2.8 s | Opens before tests end | - |
| Large (21k Python files), full map | 174 s and 5.2 GB | Deferred until post-v1 extraction | 7 to 9 s and 0.2 GB |
| Large, boxes on one screen | 1,656 | ~30 (Critical/security never folded) | - |
| Large, 413-file diff | Timed out >9 min | Incremental `.git/tellback/` cache | - |

Caching per-file records in `.git/tellback/` (never committed) keeps Homie's Python L1 hook well under 1 second without
introducing Rust during incubation.

## Key choices (revised)
- **Python first, Rust later:** Python already meets the `<1s` goal on Homie, shares Homie's existing checks, and lets the owner read every line. When Tellback moves to its own repo for 10,000-file multi-language projects, L1 can be rewritten in Rust behind the same `tellback/1` schema and T02 fixture cases.
- **No core comment edits:** L2 reads log-level boundary events, contract schemas, `SPEC.md`, and DB state checks rather than scraping inline `if` comments from `harness/*`.
- **Sound test selection:** Local runs use `TELLBACK_REACH` runtime file maps + static imports; CI and any change to configs, manifests, ports, schemas, or adapter registries always run the full suite.
- **Reviewer integration:** Tellback feeds structured evidence into the automated independent reviewer (rather than replacing adversarial review with a 1-minute page).
- **Stranger's PRs:** Drawing only reads files; running tests requires explicit `--trust`.

## What could go wrong
- **Compliance theater on six fields:** Mitigated by inline `you:` quotes, L3 `mutation-proven` badges, and automated independent reviewer audits.
- **Secret leakage in recordings/exports:** Mitigated by zero-prefix `[redacted]`, value-tracking from `Settings`/env, and a blocking export gate.
- **Too many questions / review fatigue:** Keep the page scannable in ~1 minute, never hide Critical folders, and drop noisy questions rather than muting them.
- **Going back:** Homie does not need Tellback to run. Removing `tellback/`, `.tellback/`, the hook, and the temporary Rule 15 exception undoes it cleanly.
