# 015 · What happens when someone signs in

Approved [requirements](spec.md), 29 December 2026. Base 40cd106.
[Decision register](../../docs/decisions/README.md) has no accepted entry for
environment selection. Keep the approved 002 and 005 stack and the 006 phone rules.
No additional package, independent policy service or provider branch in core.

```mermaid
flowchart LR
  Patch -->|pair and hello| Door[Front door]
  Phone -->|verified claim| Door
  Door -->|home and actor| Gate
  Store[(Encrypted settings)] --> Gate
  Gate -->|allowed resources and effective defaults| Planner
  Planner -->|missing detail| Delivery
  Planner -->|proposal| Gate
  Gate -->|current approval| Runner
  Runner -->|verified result| Delivery
  Delivery -->|public| Patch
  Delivery -->|claimed| Phone
```

## Order and ownership

One writer per task. Pin scope before each assignment. No simultaneous changes to
shared schemas, settings records, phone routes or fixtures. Follow [tasks](tasks.md).
The first change uses existing messages. Extend schemas before consumers. Never infer
login from a patch. Keep 006 T04–T07 as predecessors for live phone authorization.
Existing homes need no settings migration. Roll back by disabling overrides and rejecting
outstanding personal requests, never reinterpreting them as family jobs.

## Operations and evidence

A verified admin or member edits only their own permitted scope. Read a single current
revision and compare on write. Reject conflicting edits and fetch again. Bind jobs to
home, actor, origin, revision and expiry. Reject stale replies and stop on cancellation.
Check authority before external calls and output. Use existing operation deadlines and
stable receipts. On uncertain writes read back before retry. Persist settings and receipts,
expire personal sessions on restart and audit outcome and trace without personal content.

Run the whole Docker check against the parent plus Tellback check, claims, health and
review. Keep metadata in the existing TOML rules. Never change a threshold or mark a
component started to improve its score. Separate wire evidence from simulated device
behavior. No remote calls or spending in CI.
