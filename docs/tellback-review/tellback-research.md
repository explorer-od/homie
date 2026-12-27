# Tellback · Is this worth building?

**Yes, as a way to inspect a change in behaviour. I would stop selling the current page as evidence that a change is correct.** Its strongest demonstration was the one that went wrong. Shampoo was on the list after a timeout. Homie told the person it couldn't save it. The test accepted both facts. A good reviewer wants to know whether to ask again, what a second request would do, and who must resolve the contradiction. The animation requires that reviewer to discover and reconcile the evidence themselves.

This note accompanies the [two-page review](tellback-feedback.md). Observations below come from running commit `39c2a8e`. Design proposals and estimates about adoption are my judgment.

## Candidate update

The [local branch feedback](candidate/TELLBACK-FEEDBACK.md) records the disposition of each issue. The [primary agent handoff](candidate/TELLBACK-HANDOFF.md) describes the metadata interface, installation assumptions and remaining limits. The original prototype and its report remain the baseline. [Browser rerun](candidate-browser.log) · [Independent journey fault](proof.log) · [Transfer patch](tellback-changes.patch)

## Decisions

These are proposed changes. The observations below refer to the original checkout. A decision becomes a verified fix only after the original counterexample has been replayed and the new outcome recorded.

### 1. When can a result be called current?

The skill file is read while the house fixture installs the lists skill. Recording starts later. A list of called Python files therefore misses a dependency that actually controls the words heard by the user. The saved fingerprint and the watcher share the same omission. In a second checkout I ran all six, edited only the skill, reopened the saved runs and polled the watcher. Both views retained the old answer. [Reproduction output](fresh-before.log)

My recommendation for six routes is to mark results stale on the first observed change to a tracked or unignored project input. Keep the previous result readable with its run time. After edits settle, rerun once if the user has already granted permission for the current checkout and test command. Get a fresh decision when the code source or command changes. Keep failures and interrupted runs visible. A file change during execution must prevent the earlier run from being published as current.

The cost is extra executions on unrelated edits. Baseline Run it took 2.44 seconds here. Seven local file inventory and SHA-256 passes over 430 files (2,081,717 bytes) took 26.5 ms at the median and 57.1 ms on the first pass. This measures fingerprinting alone. The test execution dominates the cost on this checkout. Manual reruns save machine time but create another task for the reviewer. Selective reruns save time only if dependency detection includes setup, fixtures and configuration. For a larger repo, measure the extra work first and compare selected results with a clean full run. Include environment and external inputs explicitly in the evidence boundary.

**Acceptance.** Start with the original reply. Change only the skill to “Deleted {entry}.” Observe the stale indicator before execution finishes. Close and reopen during the change. The first test must fail with the changed reply. Restore the file and confirm the original six passes. Repeat with a new input, removed input, failed rerun, unchanged timestamp, rapid consecutive edits and a branch change.

### Remaining decisions in review order

| Gap | Recommended behaviour | Demonstration required |
|---|---|---|
| 2. False reply | Compare the exact words and the separately observed result with the approved example. | Full disk plus “Saved successfully” fails. Timeout plus persisted item shows uncertainty and a safe next action. |
| 3. Authorship | Show “from test description” until an identifiable reviewer accepts a specific revision. | A wish edited to require payment loses approval even if the test passes. |
| 4. Failed route | Keep the failure visible at every step. Report an unsuccessful check even when a diagnostic file was written. | A forced refusal on the success path stays visibly failed in live and exported views. |
| 5. Private data | Capture only explicitly public fields. Apply the same rule to nested values, errors and logs. | Synthetic private fields are absent from cache, events and exported source. |
| 6. Wrong request | Each route owns its observed input. Label the original example separately. | Coffee appears throughout the second route. A failed handshake shows no delivered request. |
| 7. Real execution | Link the existing two-home journey and state each substituted boundary. | Disabling SQLCipher fails the real write claim even when the fake passes. |
| 8. Portability | Use a neutral default view. Report empty discovery separately from passing tests. | Plain calculator shows a setup action, then one real route with no household labels. |
| 9. Duplicate | Derive the effect from the result and read-back, with an explicit unknown state. | A repeat records reuse of the original entry and a final count of one. |

## What is actually generated?

| Visible statement | Source, test and limit |
|---|---|
| Caller, wish, scenario title | Test module docstring. Editing only the wish to require payment made Chrome call it person-written. No approval revision was consulted. [Scenario](homie-tellback/harness/app/test_shampoo_is_over.py#L1) · [Output](details.log) |
| Request bubble | The formatter substitutes values from the first route into a shared template. Changing only route two to Coffee left Shampoo on the map and Coffee in the input. The wrong-key route verifies a token directly and sends no shampoo message, yet it displays one. [Formatter](homie-tellback/tellback/story.py#L284) · [Coffee screenshot](route-only-view.png) · [Wrong key](tellback-page-view.png) |
| Diagram | Calls and edges use runtime data. The three bands, person, device and device explanation are in the renderer. The calculator inherited a person at home with a device. [Renderer](homie-tellback/tellback/page.html#L257) · [Calculator screenshot](tiny-view.png) |
| Route ordering | Neighbouring calls in one station collapse into visits. The root visiting most distinct stations is treated as the request. Later roots appear as checks. This is a heuristic. A small write followed by a broad read can be misclassified. [Grouping](homie-tellback/tellback/way.py#L17) · [Root choice](homie-tellback/tellback/way.py#L58) |
| Decisions | Tellback infers a branch from the next executed line and keeps one occurrence per condition line. Repeated decisions in a loop can disappear. Expose the count and each distinct result. [Inference](homie-tellback/tellback/story.py#L31) |
| Writes | The repository lists write function names. Duplicate delivery showed “Saves it, seq 2 → 3” when the returned object had added=false. Distinguish attempted write, existing entry, new entry and audit update. [Configuration](homie-tellback/.tellback/types.toml#L3) · [Screenshot](duplicate.png) |
| Outcome | A title and expected kind come from test labels. The response and test result come from execution. The renderer can display the expected happy-path language on a failed test. [Fault export](decision.html#shampoo-1-0) · [Result](decision.html#shampoo-1-19) |
| Coverage | A matching test name increments the rule's test count. That count cannot tell whether the test ran, skipped, or asserted the rule. The scenarios require labelled test modules. [Reader](homie-tellback/tellback/reader.py#L117) · [Discovery](homie-tellback/tellback/story.py#L297) |

I searched the runtime for literal Homie names, paths and shampoo answers. I found no fixed shampoo answer there. The toolkit's own tests explicitly name Homie and Shampoo at `tellback/test_tellback.py:19,94–95`. The five project TOMLs span 137 lines including comments and blanks. They name areas, group folders, define icons, format values, classify effects, identify stand-ins by a Fake prefix and select a recorder. Test descriptions and part documents add more. A rename of the part label propagated in 1.36 seconds. Renaming an effect method would still require checking the handwritten list. Derive everything possible from recorded inputs and outcomes. Keep domain wording optional and versioned.

## How much of the software did it really exercise?

I ran the unmodified tests independently with a Python return hook and compared them to the export. These are the happy-path matches. [Observed returns](truth.log) · [Original export](tellback-page.html#shampoo-1-1)

| Step | File and function start | Observed |
|---|---|---|
| Identity | harness/front_door/door.py:219 | Verified bathroom patch |
| Interpretation | harness/planner/planner.py:141 | Matched homie.lists.add, Shampoo |
| Decision | harness/gate/gate.py:216 | yes, allowed |
| Write | harness/ports/storage.py:189 | FakeStore added e-1 |
| Execution | harness/runner/runner.py:197 | done, added |
| Reply | harness/app/answers.py:95 | Added Shampoo to the list. |

The tracing hook begins during the test body. Pairing, skill setup and the first send in the retry fixture precede it. The labelled tests call callbacks and a dispatcher. They use a fake clock and store. A device speaking, a network crossing and a restart cannot be inferred from these calls. [Recorder](homie-tellback/tellback/record.py#L270) · [Fixture](homie-tellback/harness/app/test_shampoo_is_over.py#L63)

| Existing route | What the test establishes | Missing acceptance evidence |
|---|---|---|
| Add | Exact reply and list in the fake | Read on another patch after restart |
| Disk full | Failed status and empty list | Exact honest reply, failure location and recovery after space returns |
| Reply lost | Non-done status and stored item | Uncertainty wording, reconciliation and safe retry |
| Disabled skill | Unsupported and empty list | Revocation between planning and execution |
| Wrong key | Direct verification raises unauthorized | Actual rejected connection, zero downstream effects and absent private output |
| Retry | One entry after fixture send and repeat | Both requests visible, stable receipt, simultaneous retry, restart, changed payload with same ID |

All four existing [journeys](homie-tellback/tests/journeys) passed locally. The real shampoo journey starts a server, pairs stand-ins and checks across homes. With the same disabled SQLCipher append, Tellback showed six passes and the journey failed at line 171. This is a concrete test to connect first. Record the subprocess with explicit request IDs or show its result and an opaque boundary until child traces exist. The matrix and first-request tests already offer languages, missing capabilities, multiple homes and first setup. Reuse these before writing more scenarios. [Journey failure](disk-journey.log) · [Original runs](journeys.log) · [Mutation outcomes](matrix.log)

## Research and product choices

1. **Make agreement reviewable.** Serenity already records how scenarios play out alongside outcomes. Cucumber defines outcomes in terms a user or external system can observe. Tellback's opportunity is to compare the approved example, current observation and last accepted observation in ordinary language. For shampoo, show the spoken reply and a second read from another patch. [Serenity manual](https://serenity-bdd.github.io/documentation/docs/guide/user_guide_intro) · [Cucumber reference](https://cucumber.io/docs/gherkin/reference/)

2. **Start from the person's question.** In one Java Whyline task all ten users of the question-based interface succeeded versus three controls. The task and participants differ from Homie owners. Test a button labelled “Why does it say it failed when the item is there?” that opens the first conflicting return and the assertion beside it. Keep the complete replay available below. [Ko and Myers, Whyline study](https://faculty.washington.edu/ajko/papers/Ko2009JavaWhylineUI.pdf)

3. **Show who approved which claim.** A 199-person experiment found that prompts encouraging independent thought reduced overreliance and also reduced user ratings. A separate preprint analysing 527 research-programming responses found confidence poorly aligned with reported verification practices. Both support testing a lightweight, selective review prompt. For changed promises, ask the owner what should happen before revealing the proposed answer. Retain the original example, author, revision and approval in a review record. Let agents propose edits for explicit acceptance. [Buçinca et al.](https://arxiv.org/abs/2102.09692) · [Study of AI-assisted scientific programming](https://arxiv.org/abs/2609.22049)

4. **Measure whether tests catch mistakes.** Coverage predicted fault detection less well after controlling for suite size in a Java study. Google describes selecting mutations useful for code review. Apply this selectively to changed claims. Flip a decision, suppress a write, change a reply. A surviving change marks the claim weak. Review changed baselines separately so regenerating output cannot bless the regression. [Inozemtseva and Holmes](https://cs.uwaterloo.ca/~rtholmes/papers/icse_2014_inozemtseva.pdf) · [Google mutation testing](https://research.google/pubs/state-of-mutation-testing-at-google/) · [Jest snapshots](https://jestjs.io/docs/snapshot-testing)

5. **Treat freshness as a correctness requirement.** Reuse requires knowing which inputs can change an output. Include fixture files, configuration, dependencies, environment identity, adapter and test code. Show stale immediately on edit. If dependencies are uncertain, rerun the affected suite before claiming freshness. Empty discovery needs its own failure state, as pytest does with exit code 5. [Bazel hermeticity](https://docs.bazel.build/versions/main/hermeticity.html) · [pytest exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html)

6. **Keep the core small.** Provide a language-neutral record for inputs, expected effects, observed effects, assertions, evidence location and boundaries. Accept pytest and existing trace data first. OpenTelemetry spans already express causal links across services. Playwright's viewer already connects actions to snapshots, source and network events. Let those tools retain diagnostic depth. Use a neutral request view for arbitrary repos. Move home, patch and device bands into Homie's optional renderer. Minimize captured fields before caching, then test both exported HTML and its embedded data with invented canaries. [OpenTelemetry traces](https://opentelemetry.io/docs/specs/otel/overview/) · [Playwright Trace Viewer](https://playwright.dev/docs/trace-viewer) · [Data minimization](https://opentelemetry.io/docs/security/handling-sensitive-data/)

## A decision the next prototype should earn

I would use today's page for onboarding and route comparison. I would still read tests to see what is asserted, use a debugger to inspect skipped setup or repeated branches, and use distributed tracing for process boundaries. The rule most likely to be skipped is requiring an explanation for every edit. A developer changing an internal helper should see a short statement of which observable outcomes were compared, what remained equivalent and what was untested. Reserve human sign-off for changed intent, changed effects or material uncertainty.

**Proposed five-minute trial.** Give unfamiliar reviewers the same set of safe, seeded changes in counterbalanced order with tests alone, current Tellback and an outcome-first version. Ask what the person heard, what persisted, whether a retry is safe, which boundary was simulated and whether to approve. Score correct answers, false approvals, time and confidence. Include a clean control to measure false alarms. Record author time and hand-written fields on a second repository. Continue only if false approvals fall without making ordinary reviews slower. If the map adds no measurable benefit over a short comparison, remove it from the default view.
