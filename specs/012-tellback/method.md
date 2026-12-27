# Tellback: the method and the format

**State:** draft, for [spec 012](spec.md) (updated per [feedback.md](feedback.md)). It names no programming language in the core format.
Python is the first in-repo implementation; parts marked "not tried" are only written down.

## The loop
1. **Say.** A person writes one plain message.
2. **Fill.** Either a person or AI can fill in the six fields from the message, the code, and the rules — having AI draft them (and optionally generate the PR description from that same record to avoid duplicate boilerplate) is optional, but reduces onboarding struggle. AI asks only for what none of these answers.
3. **Build.** Tests first, then code. Nothing is committed while a field is empty.
4. **Verify (Tellback + Automated Independent Reviewer).** Tellback generates the `tellback/1` map, ingests SARIF static/security findings (`ruff`, `pyright`, `bandit`, `semgrep`), emits change-triggered adversarial checklists, runs Layer 2 runtime/DB/contract checks (including cross-process trace stitching and black-box port diffs) and Layer 3 targeted mutations + property invariants, and opens the review page. An automated independent reviewer (different model for Critical folders) audits semantic alignment of `you:`/`Proof` claims and runs the adversarial break-attempts.
5. **Validate & Keep.** The person validates `assumed` items, inline `you:` quotes, red/yellow flags, and reviewer findings in plain words. Feedback updates the six fields first, then code and tests. After merge, lasting rules promote to the folder's `SPEC.md` and the six fields stay archived as a record.

## Bootstrapping existing or messy repos
- **Zero-config inference:** Even with no `SPEC.md` or `.tellback/`, L1 infers entry points, storage, network boundaries, and schemas (Pydantic/OpenAPI/JSON Schema) so a map works on day one.
- **LLM-assisted bootstrap, deterministically verified:** An LLM bootstrap skill can propose starter `.tellback/` files, `SPEC.md` drafts, or folder reorganizations, while Tellback's deterministic `map` and `check` immediately validate those proposals and display them on the page so the human confirms whether the bootstrap matches reality.

## The three decoupled layers
All three layers write into the single `tellback/1` JSON format:

| Layer | Runs when | Speed target | What it produces |
|---|---|---|---|
| **L1 · Static + Intent** | Pre-commit hook & CI | `<1s` on Homie | Codebase map, `SPEC.md` drift, six fields + inline quotes, automated gap questions |
| **L2 · Runtime Evidence** | `tellback review` & PR CI | Seconds | Log-level structured boundary events, persisted DB/state checks, input→output transformation/contract checks mapped to spec rules and tests |
| **L3 · Mutation Health** | `tellback review` & PR CI | Seconds–minutes (changed lines first) | Targeted fault injection proving whether linked tests fail when spec-enforcing code breaks |

## The six fields
One short file per change (`specs/NNN-name/changes/TNN.md`). It opens with the person's message, quoted as they wrote it.

| Field | The question it answers |
|---|---|
| Want | What happened before, and what happens now? |
| Examples | One that works, one that is refused, one that breaks |
| Failure | What does the person see when something it needs is missing, slow, or wrong? |
| Touches | Which data, permissions, message formats, limits, and outside services? |
| Must not change | What has to stay as it is? |
| Proof | Which test shows each line above, and whether it is **tested** or **mutation-proven** |

"Nothing" is an answer if it says where that comes from. Each line carries one source:

| Source | Means | What the program checks |
|---|---|---|
| `you: "…"` | The person said it | The exact words appear in the quoted message, and are displayed **inline beside the claim** |
| `rule: ITM-3` | An existing rule says it | The rule exists in a folder `SPEC.md` |
| `code: path` | The code already does it | The file exists |
| `assumed` | AI chose it | Shown first on the page for owner confirmation |

## Four spec-validation pillars (zero core-comment pollution)
Code-vs-spec drift is checked without editing core code comments or sprinkling `if dev:` flags:
1. **Log-level structured boundary logs & cross-process tracing:** Control trace verbosity via log level / injected `LogPort` adapter config, and propagate Spec 013's `trace` ID (`traceparent` / `X-Homie-Trace`) across HTTP/WebSocket/MCP/container boundaries so multi-process runs stitch into one timeline.
2. **Persisted DB / state checks & black-box port diffs:** Independently open the store (including across restart) and capture port inputs, outputs/errors, and persisted state diffs before/after — giving full visibility across C libraries (SQLCipher), Docker containers, and remote services without native instrumentation.
3. **Transformation & contract checks + SARIF ingestion:** Validate inputs, decisions, and outputs against versioned schemas (`*.schema.json`), and ingest standard **SARIF** static/security findings (`ruff`, `pyright`, `bandit`, `semgrep`, `CodeQL`) directly onto affected components.
4. **Mutation & property checks (L3) + change-triggered adversarial checklists:** Break spec-enforcing lines on purpose (`tested` vs. `mutation-proven`), support property-based invariant hooks (e.g., Hypothesis), and emit change-triggered adversarial checklists (parsers, storage/restart, multi-home/auth) for the automated independent reviewer.

Optional line-level Python tracing (`sys.monitoring`) may be used for drill-down debugging, never as a requirement for core code edits or narration. Narration labels come from `SPEC.md`, contract schemas, structured log events, and optional `.tellback/` overlays.

## Questions the program asks by itself
A new outside package, stored data, a setting no document names, a limit no test names, an error caught without saying which,
something kept in memory that only grows, a new way in, or a message field with no example. Each must be named in one of the six fields.

## Known Weaknesses & Mitigation Guidelines
Every Tellback page and skill file must state these limits explicitly:
- **Substring quotes can be gamed:** Showing `you:` inline beside the claim lets a human spot stretched quotes immediately; the automated reviewer audits semantic support.
- **Happy-path tests miss unwritten edge cases:** 100% coverage does not catch missing negative tests (e.g., unlisted JSON keys, two consecutive bad payloads, restart on full disk). Always pair Tellback with independent adversarial testing.
- **Logs can diverge from storage:** Always pair log traces with independent DB/state and contract checks.
- **Large diffs can hide risky leaves:** Folding is forbidden on Critical folders and any touched auth, permission, storage, or privacy boundary.

## Privacy & secret redaction
- **Zero prefix leakage:** Any redacted secret is written as `[redacted]` (never keeping leading characters).
- **Two-layer redaction:** Combine **value-tracking** (capture secret values loaded from env, `Settings`, key files, and paired tokens and scrub them anywhere they appear in strings, dicts, or logs) with broader field-name patterns.
- **Mandatory export gate:** `tellback export FILE.html` scans the full output against tracked secrets and refuses to write the file if any match survives.

## Test selection & safe folding
- **Local fast loop:** Select tests using recorded per-test runtime file reachability (`TELLBACK_REACH`) combined with static imports, so dynamic port/adapter/registry wiring is covered.
- **Sound fallback:** Always run the **full test suite** in CI, or locally whenever configs, manifests, ports, schemas, or adapter registries change (or when a language has no reader).
- **Safe folding:** Fold non-critical areas to ~30 boxes on large repos, but **never fold** Critical folders or touched security/permission boundaries.

## What it reads from a project
Every language works from day one for L1 folder maps, docs, rules, and JUnit results. Language readers add static names/imports, and runtime adapters add L2 boundary traces:

| It finds | From |
|---|---|
| A part and its purpose | A folder with code, and its `SPEC.md` or `README.md` |
| Allowed links | A `May use:` line in that document |
| A rule | A table whose first column is `Rule` |
| A message format | `*.schema.json`, with examples named `valid-…` and `invalid-…` |
| Test results | The JUnit file that the project's own test command writes |
| Public names and links between parts | The language's reader (Python AST first; tree-sitter later if needed) |
| Spec-mapped runtime evidence | Log-level boundary events, DB/state assertions, contract checks, and L3 mutation results |

## The project's own folder, `.tellback/`
Everything in it is written by people, and each file is optional.

| File | Holds | Refused |
|---|---|---|
| `types.toml` | Kinds of parts and links: name, plain meaning, icon, and how to spot one | An unknown field or type, a type that finds nothing |
| `words.toml` | The project's word, its plain meaning, and words not to use for it | A word with two meanings, a word on the "not to use" list |
| `icons/` | One small `.svg` picture per name | A missing icon, a script or web address inside it, over 20 KB |
| `look.toml` | Light or dark, colours, fonts, sizes, spacing, panels | An unknown setting, poor contrast, hiding gaps/warnings/assumptions/mutations |
| `languages.toml` | Which folder uses which reader and test command | A reader or folder that isn't there |
| `overrides.toml` | A gap's name and the reason it is accepted | No reason, a gap that is gone, a map or runtime check that disagrees with the code |

## The map's format, `tellback/1`
One JSON file that every view and check reads. It has a published schema and only changes by adding.

| Key | Holds |
|---|---|
| `about` | Project, commit, languages, counts |
| `parts`, `links` | What there is, its purpose and state, and who uses whom (with Critical-folder flags) |
| `rules`, `tests`, `contracts` | What must hold, what shows it, and the messages between parts |
| `questions`, `gaps` | What the program asks, and what is missing |
| `change` | Two commits compared, the six fields, inline `you:` quotes, and `tested` vs. `mutation-proven` status |
| `runs` | L2 boundary logs, DB/state checks, contract/transformation checks, and L3 mutation results |

## The commands
| Command | Does |
|---|---|
| `tellback map` | Draws the codebase (L1) and opens it |
| `tellback review <PR>` | Runs L1 + L2 + targeted L3 on a pull request and opens the page |
| `tellback check` | Runs L1 checks for the commit hook and CI (`--changed` reads only changed files) |
| `tellback export FILE.html` | Exports a self-contained HTML page only after passing the redaction gate |

## Approval
A person approves in GitHub after reviewing the Tellback page and the automated independent reviewer's findings. A delegation
is a line in the change's file: who gave it, to whom, for what, and until when. The check refuses an expired one or a change
outside its scope. *(Not tried.)*
