---
id: 012
title: Tellback, a trustworthy abstraction from code, specs and runs
status: draft
owner_approved:
folders: [tellback, .tellback, .claude, tools, .github, docs, specs, AGENTS.md]
contracts: none in Homie. Tellback has its own format, tellback/1
risk: Critical
---
# 012 · Tellback, a trustworthy abstraction from code, specs and runs

Every line says where it comes from: **you** (the owner's words, quoted inline), **code** or **rule** (it can be looked up), or
**assumed** (an agent chose it, so check it first). The method is in [method.md](method.md), the order of work in
[plan.md](plan.md), and the owner feedback behind this revision in [feedback.md](feedback.md).

## Why
AI writes most of the code. The owner wants one trustworthy, deterministic picture of it — connecting **intent** (what was asked vs.
what was assumed), **structure** (what parts exist and how they connect), and **evidence** (what real runs logged, transformed,
persisted, and proved by mutation) — without reading every line of code.

## Three Decoupled Layers (One Format: `tellback/1`)
Tellback is one product split into three explicit layers that all write to the same `tellback/1` schema:
- **Layer 1 · Static + Intent (`<1s`, pre-commit & CI, any language):** codebase map, doc/spec drift, six fields, inline source quotes, SARIF static/security finding ingestion, change-triggered adversarial checklists, and automated gap questions.
- **Layer 2 · Runtime Evidence (per-language adapter, on-demand / PR):** log-level boundary traces with cross-process `trace` propagation (`traceparent` / `X-Homie-Trace`), black-box port capture (inputs/outputs + persisted DB/state diff before/after), and input→output transformation/contract checks mapped to spec rules and tests (zero `if dev:` branches or comment edits in core code).
- **Layer 3 · Mutation & Property Health (PR / CI):** targeted fault injection on changed lines and property-based invariant hooks (e.g., Hypothesis) so `Proof` distinguishes **tested** from **mutation-proven**.

## What will be true afterwards
- **R1** One command draws the whole codebase from the code alone, with no AI. The first screen has a flat map, a panel
  to every other view, and a short summary. *(you: "showing a summary of what the code does")*
- **R2** All three layers write one documented format (`tellback/1`) that fits any repo. Language readers and runtime adapters
  plug in without changing the core; Python comes first in-repo, with no Homie-specific shortcuts in the core. *(you: "a defined format metadata", "start with python", "work across all languages")*
- **R3** `tellback review <PR>` opens a page on this computer and runs affected tests with the project's own command. The page
  shows what was asked (with inline `you:` quotes) beside what happens now, assumptions riskiest first, spec-mapped runtime
  evidence (boundary logs, DB state checks, contract/transformation checks), warnings, and **tested** vs. **mutation-proven**
  results. Tellback feeds into and pairs with the **automated independent reviewer**, never replacing adversarial review.
  *(you: "verify what happened was it as they intended", "part of a reviewer a automated reviewer")*
- **R4** A person may write one plain message. AI fills in six fields: want, examples, failure, touches, must not change,
  proof. Code can't pass while one is empty, every line has a source, and every `you:` quote is shown inline beside its claim.
  *(you: "mandatory to have all info", "the six")*
- **R5** A gap fails until the repo overrides it with a reason. Then it passes and shows as a warning. A map or spec claim
  that disagrees with the code or observed runtime state can't be overridden. *(you: "gaps but list them as warnings")*
- **R6** Nothing generated is saved in the repo. The check builds the static map twice and refuses a difference or a name,
  link, or test that isn't there. *(you: "save nothing", "keep it verifiable through program, lintable")*
- **R7** The commit hook and CI run Layer 1 (`<1s`). Each message says what is wrong, where, and how to fix it. A skill file
  teaches any AI the method, and the automated reviewer checks semantic alignment and adversarial edge cases.
  *(you: "we can also add precommit hook", "part of a reviewer a automated reviewer")*
- **R8** A project can change its types, words, icons, and look in `.tellback/` files. It can't switch off the six fields,
  the sources, secret redaction, or core checks, or hide a warning, an assumption, a failed test, or a surviving mutation.
  *(you: "types, vocab, icons", "customisable so people can tweak it easily as they want on how it looks")*
- **R9** Layer 1's hook takes under 1 second on Homie, and a page shows about 30 boxes at once. Bigger areas and long changes
  are folded, riskiest first, **never folding Critical folders or touched security/permission/auth/storage boundaries**.
  *(you: "huge diagrams , huge diffs", "never fold away files in Critical folders")*
- **R10** A person approves every merge and can change anything before it. They may delegate that, with a recorded scope and
  end date. *(you: "delegate this approval to ai". Scope and end: rule, HOW-WE-WORK.md)*
- **R11** Spec validation uses four mapped pillars — log-level structured boundary logs, persisted DB/state checks,
  transformation/contract checks, and mutation checks — with **zero required edits to core code comments or `if dev:` flags**.
  *(you: "based on log level, also dont just do logs but also db checks, mutation checks, tarnsformation checks")*
- **R12** Recordings, trace-level logs, and exported HTML reports redact secrets completely (`[redacted]`, zero prefix characters)
  using both value-tracking and field patterns; `tellback export` refuses to write HTML if redaction fails.
  *(you: "Never keep secret prefixes... mandatory redaction gate before tellback export")*
- **R13** Layer 1 ingests standard **SARIF** static/security reports onto affected components and emits **change-triggered
  adversarial checklists** (e.g., parser malformed-input repeats, storage restart-after-full-disk, multi-home collisions) for the
  automated independent reviewer; spec rules may also link property-based invariant tests.
- **R14** Cross-process and native boundaries stay visible without native instrumentation by propagating `trace` IDs across
  HTTP/WebSocket/MCP/container boundaries (`traceparent` / `X-Homie-Trace`) and capturing black-box port inputs, outputs/errors,
  and persisted state diffs before/after.
- **R15** Bootstrapping a repo without Tellback metadata works via zero-config inference plus an optional LLM bootstrap skill
  whose proposed `.tellback/` files or reorganizations are immediately validated and shown on the deterministic Tellback page
  for human sign-off. For everyday PRs, humans may optionally just share plain messages and let AI draft the 6-field change
  record (and generate the PR description from it to reduce onboarding struggle), while the human validates the result.

## Known Weaknesses & Guidelines
Tellback cannot prove semantic alignment between a quote and a claim, nor can it invent adversarial edge cases that no test
checked (e.g., unlisted JSON keys, repeated malformed payloads, restarts on a full disk). See [feedback.md](feedback.md) and
[method.md](method.md) for the full weakness table and mandatory guidelines:
- Never judge a PR from the Tellback page alone; pair it with the automated independent reviewer.
- Treat `tested` and `mutation-proven` as distinct states; only mutation-killed links count as proven.
- Verify persisted DB state and boundary transformations independently of log lines.

## Examples
| | Given | When | Then |
|---|---|---|---|
| Works | "The kitchen should also tell me how it ended", built by AI | `tellback review 67` | Inline quote, new behaviour, boundary log/DB/contract checks, and mutation-proven test stand side by side |
| Works | A TypeScript repo, which has no reader yet | `tellback map` | Folders and documents are drawn; missing names, links, and runtime adapter are listed as gaps |
| Refused | A change with "Failure" left empty | It is committed | The hook names the file and the empty field |
| Refused | An AI quotes words the owner never wrote in the request | CI runs | The line fails: "these words aren't in the request" |
| Refused | A secret value appears in a recorded trace | `tellback export out.html` | Secret is replaced with `[redacted]` (zero prefix chars); export fails if any tracked secret remains |
| Breaks | The tests need a package or Docker that isn't there | The page opens | It says "not run" and why. It never looks passed |

## Failure
- If nothing shows who uses a changed file, or configs/manifests/ports/registries changed, or CI is running, the **full test suite** runs and the page says why.
- A change from outside the repo is drawn, but its code isn't run until a person has read it and says so (`--trust`).
- A file that can't be fully read is listed as a gap, and the rest is still drawn.

## Touches
- **Homie's checks:** `tools/boundaries.json` adds `tellback` as an isolated folder that `harness/*`, `contracts/*`, and `patch/*` may never import. No Rust toolchain is added to `tools/` in v1.
- **CI:** one job for `tellback/` + automated reviewer integration, using Homie's existing Python/`uv` environment.
- **Packages:** stays in Python (`uv.lock`) for v1 incubation; any new package requires owner approval in `pyproject.toml`.
- **Data:** reads the checkout and runs the project's own tests with the person's rights. Recordings stay in the user's cache folder, never in the repo. Sends nothing.

## Must not change
Homie stays in Python and runs without Tellback. `harness/*` needs zero comment/docstring rewrites and zero `if dev:` branches.
No existing check gets weaker. Approved specs stay frozen, and only the owner approves them. The 3D walkthrough stays paused.

## Not included (v1)
Rust rewrite of L1 (deferred until Tellback is proven and needs 10,000-file scale), separate repository extraction (deferred until exit bar or 90-day expiry), readers for languages other than Python, 3D, hosting, and any AI inside Tellback's deterministic core.

## Privacy and safety
Icons and text from a project are shown as pictures and plain text, never run. The page stays on this computer. Quotes of a
person's request go in the repo, so they must hold nothing private. All recorded secrets are replaced with `[redacted]` (never
partial prefixes), verified by value-tracking before any export.

## Questions for the owner
Approving this spec also says yes to these. Change any of them before approving.

1. **Its own folder, `tellback/`, in Python first.** Easier to move out later, zero Rust tooling overhead in `tools/` during incubation, and directly readable by the owner.
2. **Temporary, expiring exception to Constitution Rule 15** (see exact wording in [feedback.md](feedback.md)): valid for `tellback/` and `.tellback/` until Tellback meets the exit bar below or **90 days from approval**, whichever comes first, via a standalone single-file `CONSTITUTION.md` PR.
3. **Each task's six fields go in `specs/NNN-name/changes/TNN.md`.** Your feedback changes that file, then the code. The approved spec stays frozen, and feedback that goes against it needs a new yes.

## How we'll know (Exit bar to move out & consider Rust)
It is proven, and ready to extract to its own repository (and optionally rewrite L1 in Rust for 10,000-file repos), when all of these hold:
- You have reviewed ten Homie pull requests in a row using Tellback paired with the automated independent reviewer, and nothing important was hidden by the page.
- In those ten PRs it caught every planted fault in its L3 mutation list, never leaked a tracked secret into cache or export, and never blocked a correct change.
- It maps two external Python projects with zero changes to Tellback or those repos' code comments.
- A repo in another language, with no reader, still gets its folder map, six fields, review page, and JUnit test results.
