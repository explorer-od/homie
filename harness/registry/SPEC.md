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
- **What others see:** check, switch_on, switch_off, find, digest, offered_on, choice_digest, set_unasked, runs_unasked

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| REG-1 | A new item is always off until the owner switches it on. | Install each kind and check it is off |
| REG-2 | If any file of an approved item changes, it switches off. | Change one byte |
| REG-3 | An MCP server’s tools start as “ask me each time”, whatever the server claims. Only the admin may choose that one ability runs without asking: a change that stays home and can be undone, of the exact version, in the very listing, the admin was shown. A changed or removed item is asked about again: a choice counts only for the listing it was made in, and a removal ends that. An ability ID names one ability: an item with two alike is refused, and one stored earlier resolves none. | A server that calls its tools read-only; change the item and change it back, replace it, or remove and install the same one, while the choice is saved, fail the install, remove it, remove it while it is installed again, also with a full disk or a crash, something that leaves home, two abilities with one ID in either order, another home |
| REG-4 | Removing an item keeps the person’s data. | Remove, reinstall, compare |
| REG-5 | An ability is offered on a patch only if the patch has the working parts it needs. | Remove or fail each part in turn |

## When things go wrong

| If | Then |
|---|---|
| An item file has something unknown in it | Reject it and say which line |
| A save fails part-way through installing, switching or removing | Raise the error and change nothing, in memory or after a restart. Each change takes effect in one write: a new item’s record is written before the index lists it, a removal is one write of the index that also ends the admin’s choice, and a switch is one write of its own |
| Two registries, in one process or in two, change the same home’s items at the same time | Neither loses the other’s change. Nothing is kept in memory: every call reads what is stored. The home’s items are listed in one index, written only over the value that change read (`put_kv_if`); a change that finds another wrote first reads again and merges itself in. A switch names the install it was set for, so it never carries over to a later install of the item. No registry call touches a records collection, so no item can see or change the list, and none writes a log line |
| Other registries win every one of 20 tries in a row | Stop with `RegistryBusyError` (a storage error) and change nothing |
| Items were stored by an earlier version: one plain index, or one entry per install in a collection no item can name | They stay installed, switched as they were. Their listing has no ID, so no choice counts until the admin makes one. That collection is read only while the home has no index and its log shows that version wrote it, and never written; the first install or removal in the home writes the index with every item listed |
| An installed item was saved before new optional fields were added to `homie.item/1` | Verify the original stored bytes against the stored digest first; if intact, migrate the stored record in place to the current canonical digest while keeping its enabled/disabled state, and still switch off any tampered record (`CON-12`, `REG-2`) |

## Testing

Table tests for all nine kinds of item.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
