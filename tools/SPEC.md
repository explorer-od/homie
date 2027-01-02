# tools

The checks themselves. If these are wrong, everything else can look fine when it isn’t.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built, not verified on GitHub |

Secret files are refused by name (`.env`, `*.env`, `master_key`, `*.key`), whatever they hold. Commit `.env.example`.

## Owns

- The one command that runs every check
- boundaries.json, made from the folder rules
- planned.json: the demands that wait for the task building them. It can only shrink, can't be deleted, and a demand that is due stays due
- Every check used in CI
- Rules for C files, from what the compiler built and not only from the text: what a file may include, its size, a build without warnings, and the lines and branches that
  the tests ran. Tests build C files into the folder that `NATIVE_C_OUT` names, with `--coverage`. This needs GNU
  `gcc` and `gcov`, so on a Mac run the checks in Docker
- Making Python types from the format files, and refusing changes that would break old messages
- Making a C header for each format that a patch uses. To ask for one, add an empty file with its name
  (`contracts/generated/homie_hello_1.h`) and run `uv run python -m tools.checks.formats`

## Must never

- Skip a check quietly
- Differ between a laptop and CI
- Report success when a check didn’t run

## Boundaries

- **May use:** nothing else in this repo
- **Used by:** [.github](../.github/SPEC.md)
- **What others see:** check, check fast, check <folder>

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| TOL-1 | Every check has a deliberately bad sample that it must catch. | Run each check on its bad sample |
| TOL-2 | A check that can’t run counts as failed. | Remove each tool a check needs |
| TOL-3 | Every message says what is wrong, which rule it breaks and how to fix it. | Compare messages with a fixed list |

## Testing

Good and bad samples for each check. Every test in the repository is run, wherever it sits, and every non-empty
file that is not a test or a test helper has its lines and branches counted.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
