# Tasks for 004 · Run it all locally, with clear settings and safe secrets

Only T02 is recorded here. The settings page (R3), the check for a committed secret (R8), changing the main key (R9)
and the real-provider test (R11) still need tasks.

## T02 · Set up and start the whole house in Docker
- **State:** merged
- **Holder:** builder
- **Owner question:**
- **Blocker:**
- **Merge receipt:** #56 (029b919, 2026-12-27)
- **Rule:** APP-1, REG-1, TST-1, TST-3 (from R1, R2, R5, R6, R7, R10, R12, R13)
- **Folder:** harness/app, tests/standins, Dockerfile, .dockerignore, compose.yaml, README.md
- **Needs:** 002/T13
- [x] Test written: `harness/app/test_local_setup.py`, `tests/standins/test_house.py`
- [x] Seen to fail, because: there is no key file, settings file or start that switches items on
- [x] Least code that passes, `./check` passes, folder SPEC.md updated
- [ ] Tried on Linux with Docker
- [ ] Reviewed by a different agent

The Docker files have no automatic test. They were tried by hand on a Mac.

The data is in a Docker volume because SQLite's shared memory file crashed the server (exit 135) on a folder shared
from a Mac. Three of three stress runs crashed there, and none of three on a volume. This fits
[0010](../../docs/decisions/0010-container-first.md), which asks for an attached disk and never a share.

`./check deep` ran to the end in Docker and failed: 72% of planted mistakes caught, 90% needed (2,446 of 3,378, plus one
that timed out). It tests only `tools/`, which this task doesn't change. [000](../000-foundation/tasks.md) already
records that it fails until those tests improve. The branch `000/T16-deliberate-bugs` adds them and reaches 95%.
