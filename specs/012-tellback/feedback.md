# Owner Feedback & Design Decisions for 012 · Tellback

**State:** draft feedback revision on top of PR #74 (`000/T24-tellback-spec`), incorporating lessons from prototype PR #75 (`012/T00-tellback-prototype`) and independent review of PR #76 (`013/T01-request-log`).

## Why this revision

The core thesis of Tellback is right: when AI writes most of the code, humans need one trustworthy, deterministic abstraction that connects **intent**, **structure**, and **runtime evidence**. However, comparing draft spec #74, prototype #75, and real PR reviews (#76) exposed six structural gaps that must be resolved before approving spec 012.

## Six Decisions

| # | Problem | Decision |
|---|---|---|
| 1 | **#74 and #75 contradict each other** (static multi-language Rust CLI vs. live CPython tracer + mutation health) and mix `<1s` commit checks with slow runtime tracing | Keep one unified Tellback product split into **three explicit, decoupled layers** feeding `tellback/1`: **L1** Static + Intent (`<1s`, pre-commit/CI, any language), **L2** Runtime Evidence (log-level/adapter trace + DB/contract checks), and **L3** Mutation Health (targeted fault injection). |
| 2 | **Rust inside Homie** adds 4 tooling/packaging PRs (`T03`–`T05`, `T10`) and puts a critical gate in a language the owner does not read, while Homie (~222 files) runs in Python in ~0.8–1.1s | **Incubate in-repo in Python first** under a temporary, expiring **Constitution Rule 15** exception (90 days or 10 PRs). Defer Rust rewrite of L1 and splitting into a separate repo until Tellback is proven and needs 10,000-file scale. |
| 3 | **Compliance theater & happy-path bias:** substring `you:` checks and JUnit pass checks can be gamed; PR #76 had 100% branch coverage yet hid 4 must-fix bugs (`log.py` unlisted key leak, shared `"invalid"` trace, duplicate `log.full` on restart, surviving `home_id` mutation) | Distinguish **`tested`** vs. **`mutation-proven`** in `Proof` (requiring L3 mutation-kill), display every `you:` quote inline beside its claim, integrate Tellback with the **automated independent reviewer**, and document Tellback's weaknesses and mitigation guidelines directly in the spec/manifesto. |
| 4 | **Core-code comment coupling (`#75`):** editing 16 core Python files and 18 `SPEC.md`s for prose narration pollutes core code, rots, and trips `test-first` | Zero required edits to core comments/docstrings. Control trace verbosity via **log level / adapter config** (no `if dev:` branches in core logic), and validate code against specs through **four independent pillars** mapped to spec rules and tests: structured boundary logs, persisted DB/state checks, transformation/contract checks, and mutation checks. |
| 5 | **Weak secret redaction (`#75` `record.py`):** kept 4-character secret prefixes (`SHOWN = 4`) and only matched a narrow variable-name suffix list | Never emit secret prefixes (always `[redacted]`). Combine **value-tracking** (redact any loaded key/token/env secret anywhere it appears) with broader field patterns, and enforce a mandatory redaction gate before `tellback export` writes HTML. |
| 6 | **Unsound test selection & unsafe folding:** static import graphs miss port/adapter registries and JSON manifests; folding 1,656 nodes to ~30 boxes can hide a critical security file | Combine per-test runtime file reachability (`TELLBACK_REACH`) with static imports for fast local runs; always run the **full test suite** in CI or when configs, manifests, ports, or registries change; **never fold** Critical folders or touched security/permission boundaries. |

## Manifesto: Known Weaknesses & Guidelines to Tackle Them

Tellback is a deterministic lens, not an infallible oracle. Every contributor and reviewer must keep these five limits visible:

| Known weakness | What goes wrong | How we tackle it |
|---|---|---|
| **Syntactic provenance ≠ semantic truth** | An AI can quote a real phrase from the owner's prompt that does not actually justify the behavior, or link a passing test that does not assert the claim. | Show every `you:` quote inline right beside its claim for 2-second human scanning; require L3 mutation-kill for `mutation-proven` status; have the automated independent reviewer audit semantic alignment. |
| **Blind to unwritten adversarial cases** | 100% coverage and clean happy-path traces still miss unthought-of inputs (e.g., unlisted JSON keys, repeated malformed payloads, restarts after full disk, sub-millisecond cutoffs). | Never judge a PR from the Tellback page alone. Pair Tellback with an automated independent reviewer that runs adversarial break-attempts (restarts, concurrency, malformed inputs, boundary values, two-home collisions). |
| **Logs can claim what storage didn't do** | A log event can report `"saved"` even if a write failed, rolled back, or corrupted state. | Pair structured boundary logs with independent **persisted DB/state checks** and **transformation/contract checks**, all mapped back to spec rules. |
| **Runtime tracing perturbs timing & misses non-Python hops** | Heavy tracing can mask tight deadline bugs and cannot see inside C libraries (SQLCipher) or separate containers. | Default L2 to lightweight log-level boundary events + contract/DB checks; keep line-level `sys.monitoring` optional for drill-down debugging only. |
| **Folding large diffs can hide risky leaf files** | Collapsing hundreds of files into ~30 boxes via heuristics can bury a permission or crypto edit. | Hard-pin all Critical folders and any touched permission, auth, storage, or privacy boundary so they are never folded away. |

## Proposed Temporary Exception to Constitution Rule 15

When spec 012 is approved, a standalone single-file PR touching only [CONSTITUTION.md](../../CONSTITUTION.md) (per Rule 17's single-change rule and `CON-9`) should add a time- and milestone-bounded exception under **Rule 15**:

> **Temporary exception (Rule 15 — Tellback incubation):** `tellback/` and `.tellback/` may be incubated inside this repository in Python for Homie alone until Tellback meets spec 012's exit bar (10 consecutive Homie PRs + 2 external Python repos) or **90 days from approval**, whichever comes first, after which `tellback/` moves to its own repository and this exception is removed. `harness/*`, `contracts/*`, and `patch/*` must never import or depend on `tellback/`, and all other constitution rules (boundaries, secrets, pinned packages, tests) remain fully enforced.
