# Specs

One numbered folder for each change. The owner approves `spec.md` before a plan is written.

```
specs/012-reminders/
  spec.md    what and why, for the owner. Two pages at most
  plan.md    how, for the builder. Exact files, tests and order
  tasks.md   small tasks, each with its rule number and test
  notes.md   what was tried, what went wrong, what was handed over
```

| Status | Meaning | Who sets it |
|---|---|---|
| draft | Being written | Any agent |
| approved | May be planned and built | The owner only |
| dropped | Withdrawn by a separate recorded decision | Owner |

Freeze approved spec text. A changed requirement needs a successor revision with new owner approval. Track building, blocked and merged progress in the [assignment ledger](../docs/HOW-WE-WORK.md#many-agents-at-once). Close only when every requirement has merged evidence and its current folder rule. The integrator consolidates notes from per-task handoffs.

A spec describes one change and is then history. The folder's `SPEC.md` describes how things are now.

## How the status view works

Use the existing tasks.md under a numbered spec. Update the [task fields](_templates/tasks.md) in place when work changes. The coordinator owns shared edits. These fields describe visible progress only. They never authorize work, replace a protected assignment or publish a private handoff.

- **Needs you** comes from the open Decisions table, open product conflict headings and task Owner question fields. Include the actual question. On resolution record the outcome in its governing source, remove the open entry and clear the field. Keep the table headers. Rename a resolved conflict heading and update references.
- **Blocked** uses the Blocker explanation or blocked state. Clear it on recovery. An unanswered owner question takes priority so a task only appears once.
- **In progress** includes active, review and queued tasks. Use a public role or alias as Holder. The view also recognizes checked steps on a planned task. Tick only completed steps.
- **Planned** starts with the roadmap below. A numbered draft replaces its roadmap entry. When approved tasks exist, they replace the spec summary. Mark pending tasks planned or ready. The view excludes dropped specs, cancelled tasks, examples and templates.
- **Built** requires a merged task and a Merge receipt referencing the reviewed revision. Missing evidence shows as blocked. A checked list alone never proves a merge. Existing offline handbook tools are labeled separately using the design walkthrough. The view does not verify host receipts or prove deployment.

Use one task heading per T-number. Keep fields on individual lines and use plain text. Update the current workspace. Work in isolated clones becomes visible only when the records sync here. The board never infers work from chat, a private session or an uncommitted code edit.

## Order for the first version

The numbers below are the first outline. [001](001-automatic-review/spec.md) became automatic review, and
[002](002-first-slice/spec.md) is a thin first slice across several rows below.

[005](005-engine-thin-slice/spec.md) is the approved spec for the engine that chooses what to do. Then come
[006](006-permissions-and-phone-page/spec.md) permissions and the phone page,
[007](007-money-and-activity/spec.md) money and activity, [008](008-memory/spec.md) memory and
[009](009-skills-and-tuning/spec.md) skills and tuning. The numbers in the table are historical.

The speech test comes before all of this. It needs people and a phone, not this repo. If it fails, several specs below change.

| Spec | What it delivers | Needs |
|---|---|---|
| [000 Foundation](000-foundation/spec.md) | The checks, CI and empty folders. Nothing else starts before it | Your review |
| 001 Contracts | Formats, examples and generated types | 000 |
| 002 Ports and fakes | The plugs, with a pretend version of each | 001 |
| 003 Records | Storage, separate homes, undo, erase | 002 |
| 004 Registry | Items switched on, off and updated | 003 |
| 005 Gate | What's allowed, and approvals | 004 |
| 006 Runner | Running one ability, and calling extensions in their own containers | 005 |
| 007 Clock | Timers and reminders | 003 |
| 008 Planner | Known phrases first, then the AI model | 004 |
| 009 Delivery | Fitting the answer to the patch | 004 |
| 010 Front door | Pairing, sign-in and family | 003 |
| 011 One whole journey | "Shampoo is over", from phone to list, on the real harness | 005 to 010 |
| 012 Phone app | The five screens | 010 |
| 013 to 018 | Lists, reminders, timers, chores, routines, questions. These can be built at the same time | 011 |
| 019 Spare phone as the bathroom patch | The first real use in a room | 012, 013 to 018, speech test passed |
| [010 Permission rule](010-permission-rule/spec.md) | Who may give a lasting yes | Owner merge |

Specs for the four devices, music, recipes and outside services come after two people have used 019 for two weeks.
