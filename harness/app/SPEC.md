# harness/app

Joins the parts into one program.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Built (settings, runtime, HTTP/WebSocket server, `python -m harness.app` CLI) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- Reading settings
- Connecting ports to adapters
- Passing verified identity, approved context and gate results between components. Route model access through the gate before invoking a provider. Pass the selected audience and scope to delivery
- Starting and stopping in order

## Must never

- Contain a rule or a decision
- Be imported by anything

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md), [harness/records](../records/SPEC.md), [harness/registry](../registry/SPEC.md), [harness/gate](../gate/SPEC.md), [harness/runner](../runner/SPEC.md), [harness/planner](../planner/SPEC.md), [harness/clock](../clock/SPEC.md), [harness/delivery](../delivery/SPEC.md), [harness/front_door](../front_door/SPEC.md), [harness/adapters](../adapters/SPEC.md)
- **Used by:** nothing
- **What others see:** The program itself.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| APP-1 | A wrong setting stops the start and names the setting. | Each setting missing, misspelt and out of range; a main key that does not open the data already stored |
| APP-2 | Stopping finishes or undoes what was running. | Stop in the middle of each journey |

## Undo and first run

- Undo takes back the last new change that the same patch made with the same item. The runtime keeps that receipt in the home's own store, so it survives a restart and goes when the home is erased. A duplicate add, another patch's add or a list read never moves it. The one exception is the same patch retrying its own request after its answer was lost: that is still its own change, so undo means it. Receipts are opaque.
- A fresh home has no items, so every request gets "unsupported". The owner installs an item and then switches it on; until then it stays off (REG-1). The test `test_rec3_first_run_install_and_enable_then_undo_survives_restart` walks this path from an empty home.
- The owner does this with the real command, which makes the one change and exits without starting the server:
  - `python -m harness.app --home HOME --install PATH/item.json` checks the file against `homie.item/1` and installs it for that home, switched off. It prints `INSTALLED home=HOME item=ID state=off`.
  - `python -m harness.app --home HOME --switch-on ID` switches an installed item on for that home and prints `SWITCHED_ON home=HOME item=ID`. Installing never switches on by itself.
  - Without `--home`, `HOMIE_BOOTSTRAP_HOME` names the home. A file that cannot be read, a file that is not an item, an item id that is not installed in that home, no home, or mixing these with `--issue-code` stops with an error naming the option and a non-zero exit. Errors never repeat the file's contents.
- `python -m harness.app --issue-code HOME` starts the server and prints one `PAIRING_CODE home=HOME code=...` line per `--issue-code`; it may be given more than once, for more patches or homes. The journey in `tests/journeys/test_shampoo.py` sets up both homes and starts the server only through these commands.

## Settings and keys

- A key file that is missing, readable by others, weak, an example or inside the data folder stops the start. So does a key the stored data was not written with. No message shows the key.
- Settings come from defaults, then the settings file, then the environment. A secret is never read from the settings file.
- The start command alone gives a home that works, with the items the owner's settings switch on.
- `--codes N` prints N pairing codes for each home named. `--setup` makes the key file and stops.
- The stored data is opened before the key's mark is first recorded, so a wrong key can't lock out the right one.

## Testing

Start it for real in each setup.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
