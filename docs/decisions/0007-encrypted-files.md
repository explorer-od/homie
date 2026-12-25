# 0007 · One encrypted SQLite file for each home and each person

**State:** proposed · **Scope:** harness/records and its storage adapter · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

*Revised on 25 December 2026, before approval, because [0010](0010-container-first.md) removes the main objection to SQLCipher.*

## Collision check

Key: records.encryption. It extends [0005](0005-local-ledger.md), which chooses SQLite and its settings, and changes nothing in it. It answers the question the [stack](../HOW-WE-WORK.md#technical-stack) left open by naming SQLCipher for evaluation. It supports REC-1 and REC-5 in [records](../../harness/records/SPEC.md).

## Need

If the home computer or a backup is stolen, nobody should be able to read the family's lists and private notes. The harness is now built once as a Docker image, so a C compiler is needed only there.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| No encryption in the files | Fails if a disk or backup is taken | - | None | Low |
| **SQLCipher** | Meets them. Detects changes to the file | [Its project page](https://github.com/sqlcipher/sqlcipher) and the [small trials](../TECH-STACK.md), from Python | Widely used. Needs a C compiler, now only when the image is built | Medium. Files must be converted |
| ncruces SQLite for Go with AES-XTS | Contents hidden. Changes to the file aren't detected | [small trials](../TECH-STACK.md) | Pure Go. Small team behind it | Medium. Files must be converted |

## Proposal

Use SQLCipher with one key for each file. It hides the contents and notices changes to the file. Pass the main key in as a secret, never beside the files. Keep it behind the storage port, so it can be replaced.

The strongest objection is that SQLCipher follows new SQLite versions with some delay, and the Python package that connects to it (sqlcipher3) must stay maintained.

These rules were added to the draft folder contracts and the boundary map on 25 December 2026:

- Records: every file has its own key, and the key is never stored beside it.

## Evidence required before acceptance

Everything in [0005](0005-local-ledger.md), run on the encrypted files. In addition: read by a wrong key fails, a planted word is absent from the file, its journal and temporary files, a damaged page is reported, and a lost key gives a clear message. Repeat the sudden-stop trial inside the container. The trial with SQLCipher from Python passed. It covered sudden stops of the program, not a power cut.

## Exit and reconsideration

Export through the port, import into the replacement, compare counts and receipts, then switch the binding. Reopen if the package is abandoned or a review finds a fault.
