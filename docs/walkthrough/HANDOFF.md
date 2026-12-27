# PR 73 agent handoff

Start from `011/T02-walkthrough-evidence` based on `011/T01-walkthrough` at 722846e.
Review the delta with `git diff 722846e...HEAD`. Preserve the existing Run your homie panel,
same-computer access rules and expected-run comparisons. The review work is on a separate branch.
Check for newer PR commits before integrating. Spec 011 is draft. Follow AGENTS.md and get an independent review.

## Owner's goal

A reader should see what each step does today and open the supporting code, independent test
and current result. Every behaviour change should update these together. See spec 011 R11–R13
and docs/walkthrough/SPEC.md WLK-8 through WLK-12 for proposed acceptance criteria.

## Changes in this branch

- db9c18f updates layout, mobile framing, navigation, scenario order, step controls, provenance,
  source completeness, and recording errors. Six scenes use household data. Two use scripted jobs.
  Cart approval is an illustration. The shop example exercises a simulated price request.
- check/docker builds the displayed data on the host, then mounts it read-only into offline Docker.
  check/validate.py checks six contracts, sources, references, 29 routes and 10 jobs.
  Nine household cases use pairing, HTTP and WebSockets against the server, including simultaneous
  requests, duplicate entries, output channels, cross-patch undo and Marathi and Hindi.
- 53dd1c8 adds the languages household expectation. The previous 94 run entries stayed identical.
  Distinguish baseline comparisons from independently authored assertions.

## Reproduce from repo root

1. Run `docs/walkthrough/check/docker` with Docker running. The combined implementation passed 94 tests.
2. Run `docs/walkthrough/open check`. The baseline update produced 84 passes and 11 known faults.
3. Run `npm ci` and `npm run check` in docs/walkthrough/check. The Node sweep checked 105138
   links with zero broken links. The panel test typed two requests, followed 14 steps and displayed 95 runs.
4. Run `docs/walkthrough/open` and open the printed local address. Chrome checks of the 16 scenarios
   and ten jobs predate the panel integration. Recheck the merged header and mobile controls in Chrome.
5. Run `tests/standins/local.sh check all --base 722846e` for the follow-up delta and check the combined
   branch against the current PR base separately. The earlier review branch failed scope and test-first.
   Recheck both on this branch. The new rules in the draft describe future enforcement.

## Remaining work

Inventory each claim in all 16 scenes, the component details, diagrams, explanatory text and 74 gaps.
Map each to an independent assertion and source. Start with the known faults below. Add missing tests
through public interfaces. Check refusals, persisted effects, wrong recipients, timeouts and restarts.
For planned interactions link acceptance cases. Mark the actual scope of simulated patches, scripted
models and the pretend shop. Real hardware, speech and external purchases require separate evidence.

Extend the panel to show step-level evidence, checkout fingerprint, freshness, failures and missing cases.
Wire the check into PR validation. Test intentional behaviour regressions even when recordings are refreshed.
Review each expected change against the spec before accepting a new baseline.

## Known faults from the local replay

- A brand-new patch in a home with nothing installed
- The microphone breaks: the skill that needs it is no longer offered
- Switch the lists skill off, then ask
- An item that tries to run equipment
- Something private asked at a shared patch
- A known phrase whose item must ask each time
- The engine asks for something that was never offered
- Another skill has a broken phrase
- It needs somebody's yes
- It's private
- It was saved, but no answer came
