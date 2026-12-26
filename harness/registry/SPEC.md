# harness/registry

The list of everything Homie can do, who switched it on and exactly what it may touch.

| | |
|---|---|
| Level | **Critical** |
| Proof needed | 100% of lines run, 90% of deliberate bugs caught |
| Who approves a change | Another agent, and the owner |
| State | Built (install, switch_on/off, persistence, integrity check, offered_on) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Checking, switching on, switching off and updating items
- Which patches can offer which ability
- The exact version the owner approved

## Must never

- Run an item
- Decide whether one request is allowed
- Let an item widen its own permissions

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md)
- **Used by:** [harness/gate](../gate/SPEC.md), [harness/runner](../runner/SPEC.md), [harness/planner](../planner/SPEC.md), [harness/delivery](../delivery/SPEC.md), [harness/app](../app/SPEC.md)
- **What others see:** check, switch_on, switch_off, find, digest, offered_on

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| REG-1 | A new item is always off until the owner switches it on. | Install each kind and check it is off |
| REG-2 | If any file of an approved item changes, it switches off. | Change one byte |
| REG-3 | An MCP server’s tools start as “ask me each time”, whatever the server claims. | A server that calls its tools read-only |
| REG-4 | Removing an item keeps the person’s data. | Remove, reinstall, compare |
| REG-5 | An ability is offered on a patch only if the patch has the working parts it needs. | Remove or fail each part in turn |

## When things go wrong

| If | Then |
|---|---|
| An item file has something unknown in it | Reject it and say which line |
| A save fails part-way through installing, switching or removing | Raise the error and change nothing, in memory or after a restart. Each change takes effect in one write: a new item’s record is written before the entry that lists it, a removal is one edit of that entry, and a switch is one write of its own |
| Two registries, in one process or in two, change the same home’s items at the same time | Neither loses the other’s change. Nothing is kept in memory: every call reads what is stored. Each install adds its own entry to a collection no item can name (longer than any name an item may give), and a removal edits only that entry, so no change rewrites what another wrote. A switch names the install it was set for, so it never carries over to a later install of the item. Each of these writes has a log line naming only that collection |
| Items were stored by the previous version, in one index | They stay installed, switched as they were. The first install or removal in that home gives each its own entry, then deletes the old index |

## Testing

Table tests for all nine kinds of item.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
