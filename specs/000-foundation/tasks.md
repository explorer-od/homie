# Tasks for 000 · Foundation

## T01 · Result type and runner
- **State:** built locally, not reviewed or merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TOL-2 (from R1, R4)
- **Folder:** tools

## T02 · Folder boundaries
- **State:** built locally, not reviewed or merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TOL-1 (from R3)
- **Folder:** tools

## T03 · Specs, links and claims
- **State:** built locally, not reviewed or merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TOL-3 (from R3)
- **Folder:** tools

## T04 · Tidy, tests and coverage
- **State:** built locally, not reviewed or merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TOL-2 (from R2, R3)
- **Folder:** tools

## T05 · Test-first and weakened tests
- **State:** built locally, not reviewed or merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TOL-1 (from R3)
- **Folder:** tools

## T06 · Scope, keys and dependencies
- **State:** built locally, not reviewed or merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** TOL-1 (from R3, R11)
- **Folder:** tools

## T07 · CI workflows and repo setup
- **State:** built locally, not reviewed or merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:**
- **Rule:** GIT-1 (from R1, R5, R7)
- **Folder:** .github

## Not done yet

- Deliberate bugs: a full run on 26 December 2026 tried 3,378 planted mistakes and the tests caught 95%. Critical folders need 90%. It ran in Docker on a Mac, not on GitHub. It runs nightly and is not part of all-checks.
- R5 and R7: branch protection is not set yet. `.github/protection.json` records the wanted settings; nothing compares them, and no issue is raised.
- Publication gates: no licence file, code of conduct or private security reporting route.
- R6: no separate automation identity.
- R2: time limits not measured on a reference laptop.
- R9: fork and queue events not tried. R10: no assignment record. R12: no release signing.
- No scan for known vulnerabilities or licences.
- No independent review.
- The baseline job installs packages from the base revision, so a change that adds a package fails it.
- Bootstrap: two tests in the first red: commit already passed, and the failure-path tests in tools/tests/test_edges.py were written after the code.
