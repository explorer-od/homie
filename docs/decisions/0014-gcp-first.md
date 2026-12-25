# 0014 · Google Cloud first, movable to any cloud

**State:** proposed · **Scope:** where the harness runs · **Decision owner:** project owner

*The owner asked on 25 December 2026 to build on Google Cloud for now, extendible to all clouds. The service and region below are a proposal.*

## Collision check

Key: cloud.provider. No earlier record. It narrows [0010](0010-container-first.md), which chooses one container, cloud first, and changes nothing in it.

## Need

The harness must be always on, keep [encrypted SQLite files](0007-encrypted-files.md) on a disk of its own, and run as one copy at a time. Moving to another cloud must not mean rewriting it.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| **One Compute Engine VM with a persistent disk, in Mumbai** | Meets them | A normal disk, as SQLite expects. The free VM is only offered in [US regions](https://cloud.google.com/free/docs/compute-getting-started), so this one is paid | We update the machine. Price not confirmed | Low. Any Linux VM with a disk can run it |
| Cloud Run with a storage bucket mounted | Fails | The mount has [no file locking](https://docs.cloud.google.com/run/docs/configuring/services/cloud-storage-volume-mounts) | No machine to look after | Low |
| Cloud Run with a managed database | Would replace 0005 and 0007 | Not tried | More services to pay for | Medium |
| Kubernetes (GKE) | Meets them | Not tried | Far more to run than one container needs | Medium |

## Proposal

Run the same container on one VM in Mumbai (`asia-south1`). Three things keep it movable:

1. The harness never calls a Google service directly. Secrets arrive as files or settings, and data is a folder on disk.
2. Backups leave through one small storage port, with an adapter for each cloud.
3. Everything specific to a cloud lives in one deployment folder for that cloud. A plain Docker Compose setup for any Linux server comes first, and Google Cloud builds on it.

The strongest objection is that one VM is a single point of failure: while it is down, the home's voice features are down.

```mermaid
flowchart LR
  P[Patches and phones] -->|secure connection| V
  subgraph G[Google Cloud, Mumbai]
    V[VM: the Homie container] -->|reads and writes| D[(Disk: encrypted files)]
    V -->|daily encrypted copy, through the storage port| B[(Bucket)]
  end
  V -.->|move: same container, copy the files| O[Any other cloud or a home server]
```

In words: patches talk to one container on one machine. Its files sit on that machine's disk and are copied daily to a bucket. To move, run the same container elsewhere and restore the files.

## Evidence required before acceptance

Start, update, sudden stop and restore as in [0010](0010-container-first.md), on the VM. Then restore a backup onto a server outside Google Cloud and compare counts. A confirmed monthly price. A check that no Google library is imported outside its adapter.

## Exit and reconsideration

Restore the latest backup elsewhere, point the web address at it, then delete the VM. Reopen if one VM can't keep up or its downtime hurts daily use.
