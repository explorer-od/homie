# Decisions

Only accepted rows govern an implementation. Each key names a technical question with one current answer. The project owner records a disposition after affected maintainers review conflicts.

| Number | Decision | State | Decision keys | Replaces | Approval evidence |
|---|---|---|---|---|---|
| [0001](0001-one-repo.md) | One repo | proposed | project.repository | - | - |
| [0002](0002-go-core.md) | Go for the harness, TypeScript for the app, C for the patches | proposed | harness.language, app.language, patch.language | - | - |
| [0003](0003-red-proof.md) | Test-first is proved, not promised | proposed | checks.red-proof | - | - |
| [0004](0004-strict-merge.md) | Strict merging | proposed | checks.merge-policy | - | - |
| [0005](0005-local-ledger.md) | SQLite WAL on local disk with one writer per data boundary | proposed | records.local-store | - | - |
| [0006](0006-skill-box.md) | Skill programs run in a WebAssembly box | proposed | items.isolation | - | - |
| [0007](0007-encrypted-files.md) | One encrypted SQLite file for each home and each person | proposed | records.encryption | - | - |
| [0008](0008-drawn-text.md) | The harness draws the text on patch screens | proposed | patch.text-rendering | - | - |
| [0009](0009-phone-app.md) | A Preact web app at your own web address, wrapped later | proposed | app.framework, app.reach, app.packaging | - | - |
| [0010](0010-container-first.md) | Cloud first, in one Docker container | proposed | harness.hosting | - | - |
| [0011](0011-python-core.md) | Python for the server, TypeScript for the app, C for the patches | proposed | harness.language, app.language, patch.language | 0002 | - |
| [0012](0012-simple-extensions.md) | Three ways to extend Homie: steps, a guide or an MCP server | proposed | items.isolation | 0006 | - |
| [0013](0013-licence.md) | Apache-2.0 for software, CERN-OHL-P for hardware | proposed | project.licence | - | - |
| [0014](0014-gcp-first.md) | Google Cloud first, movable to any cloud | proposed | cloud.provider | - | - |
| [0015](0015-gemini-models.md) | Gemini 4 Hydrogen through Vertex AI, with Gemini voices | proposed | model.provider, speech.provider | - | - |
| [0017](0017-engine.md) | One replaceable engine runs the loop, and Homie controls every call | proposed | harness.orchestration | - | - |

## How to use the register

Read the [decision framework](../HOW-WE-WORK.md#decision-framework) and [stack](../HOW-WE-WORK.md#technical-stack) before proposing a replacement. Copy the [template](template.md) only for a consequential change. Allocate the next available ID at integration and never recycle a published ID.

The table is the current index. Individual records retain the state at the time they were written. For each disposition add one dated entry below with decision ID, exact record revision, outcome, owner approval link, evidence, affected scope and any predecessor. Mark a predecessor superseded only when its replacement is accepted. Keep rejected records searchable.

## Conflict review

1. Search the [vocabulary](../VOCABULARY.md), existing keys, affected folder rules and consumer contracts. Reuse a key for the same question. A changed name, new folder or different model never creates an exemption.
2. Compare assumptions, permissions, ownership, wire compatibility and recovery requirements. Cite possible conflicts in the proposal, including related keys. If two proposals compete, list them as alternatives and pause work that depends on the choice.
3. Accept one answer per key. Record the exact approval review URL. When replacing an accepted row, link the predecessor ID in Replaces, retain its history and mark it superseded in the same change. Cover every old key. Carry forward unchanged answers explicitly. Never silently drop one language from a multi-language decision.
4. Recheck decisions after a concurrent merge. A second proposal remains proposed or becomes rejected. Never merge a second accepted answer to a live question. Retain prior history and link the resolution in the handoff.

The register uses lowercase dotted keys, comma-separated lists and a dash for an empty field. Approval evidence must link to a reviewed record for accepted and superseded decisions. The handbook checks structure, overlap and succession. A human verifies the approval, revision, meaning and effect across different keys.

## Disposition history

No decisions have been accepted yet.

### 25 December 2026 · Format files are the source

Asked where message formats are written, the owner answered "option B": JSON Schema files are the source and Python types are made from them. This changes the one line of 0011 that said Python types produce the schema. The rest of 0011 is unchanged.

### 25 December 2026 · Approved as part of spec 002

The owner [approved spec 002](../../specs/002-first-slice/approval.md), which names 0005, 0007, 0010, 0011 and 0012 and permits building on them. Their State stays proposed until the tests listed in each record exist.

### 25 December 2026 · Owner agreed the direction

The owner was asked in conversation to approve the stack, closed products under Apache-2.0, and private reminders and notes waiting for the installed phone app. The answer was “yes lets finalise this”.

| Records | What was agreed | Still needed before accepted |
|---|---|---|
| 0005, 0007, 0010, 0011 | Python in one Docker container, cloud first, with encrypted SQLite | A reviewed approval link, and the tests listed in each record |
| 0008, 0009, 0012 | Text drawn by the server, a Preact web app, extensions as steps, guides or MCP servers | The same |
| 0013 | Apache-2.0, CERN-OHL-P and CC BY 4.0 | The same, plus a licence check by someone qualified before the repo opens |
| 0002, 0006 | Not going ahead with Go or the WebAssembly box | Marked superseded when 0011 and 0012 are accepted |

Later the same day the owner said “accept and close”. The choice is closed and should not be reopened without new evidence. The State column stays proposed only because the two conditions above are unmet.

Design and trials should follow this direction. It does not permit product code. 0001, 0003 and 0004 were not part of the question. The conversation has no link that a reviewer can open, so the owner's review of the first pull request supplies it.
