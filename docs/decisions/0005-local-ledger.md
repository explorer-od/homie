# 0005 · One local writer per data boundary

**State:** proposed · **Scope:** harness/records and its storage adapter · **Decision owner:** project owner

*The owner agreed to this direction on 25 December 2026. See the [register](README.md) for what is left before it is accepted.*

## Need

A household should be able to add shampoo, lose power before the reply and retry without creating a second entry. It must work without another server. The shared list and private notes have different grants and recovery boundaries.

## Options

| Option | Fit for this requirement | Cost and risk |
|---|---|---|
| In-memory list | Useful test fake | Loses acknowledged entries on restart. Fails the durability requirement |
| JSON file and lock | Simple export format | We would have to design atomic updates of entry, receipt, audit and delivery state, plus concurrent recovery |
| SQLite WAL on local disk | One transaction can hold those changes in one database. Fits a single host | One writer per database. Monitor checkpoints, busy timeouts, disk use and backup integrity |
| PostgreSQL behind the same port | Candidate for concurrent writers across hosts | Adds server lifecycle, credentials and recovery work. No demonstrated multi-host write requirement for the first household |

## Proposal

Use the [records boundary](../../harness/records/SPEC.md). Queue writes to one local writer per database. Keep each mutation, its minimum audit record, idempotency result and any pending delivery in the same transaction. Acknowledge after commit. Attempt external delivery separately. An uncertain external outcome requires reconciliation before retry. Keep private storage separate. Never assume atomic commit across databases.

Use local storage with WAL and synchronous FULL. Check effective settings at startup. Stop writes on incompatible configuration. Bound queue wait by the operation deadline. Use a consistent backup and verify restore in a fresh directory. Never copy just the open database file. A shared network filesystem is outside this profile.

## Evidence required before acceptance

Run the same synthetic workload against the proposed Python adapter and a fake on a recorded target host. The Python reference is prior design evidence only. Record tool versions, storage medium, workload, peak queue depth, p95 commit latency, backup size and restore time.

- Kill the writer immediately before commit and after commit before reply. Retry the same operation. Require exactly one entry and one committed outcome after recovery.
- Fail the audit write, fill storage and revoke a grant during queueing. Require no false success and no unauthorized mutation.
- Hold a reader open during writes. Verify bounded queue waits and checkpoint recovery. Restore a backup, check integrity and reconcile pending deliveries without resending.
- Agree on latency and recovery budgets before measurement. A process kill cannot establish behavior under real power loss.

## Exit and reconsideration

Reopen if multiple hosts must write the same store or repeated representative workloads miss the approved budget after query and queue tuning. First compare a second adapter using identical fixtures. If migration is approved, pause writes, take and verify a backup, import into a separate store, compare receipts and counts, then switch one binding. Before new writes, revert by switching back. After new writes, reconcile the delta before rollback.

See [SQLite WAL](https://sqlite.org/wal.html), [synchronization modes](https://sqlite.org/pragma.html#pragma_synchronous) and [online backup](https://sqlite.org/backup.html).
