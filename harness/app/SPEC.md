# harness/app

Joins the parts into one program.

| | |
|---|---|
| Level | **Core** |
| Proof needed | 100% of lines run, 80% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Built (settings, runtime, HTTP/WebSocket server, `python -m harness.app` CLI; words that only mean cancel, said where a question was asked, close that question) |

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
| APP-1 | A wrong setting stops the start and names the setting. The first start marks the data folder with the main key before storing anything else, so a later start with another key is refused before it serves, issues a code or writes. A folder from an earlier version has no mark but may hold homes: before the mark is written, the key must open the file of a home the start names (`HOMIE_BOOTSTRAP_HOME` or `--issue-code`), and a folder holding homes none of which is named is refused until one is. A refused start leaves the folder exactly as it was. | Each setting missing, misspelt and out of range; a main key that does not open the data already stored, before and after the first pairing, and over folders of earlier versions (one home, two homes, the first erase list), comparing every file before and after |
| APP-2 | Stopping finishes or undoes what was running. | Stop in the middle of each journey |

## The engine, approvals and trial homes

- A known phrase that saves or undoes something and gets no reply in time says that nobody knows whether it happened, in place of the item's own words. A read that gets no reply changed nothing, so it keeps them (HAR-3).
- A step whose outcome is unknown makes Homie say so, in place of the model's words; a job where nothing was said or done is not called done (R11).
- A request no phrase knows goes to a saved job when `HOMIE_ENGINE` is on (HAR-3). A known phrase never uses the engine. With it off, the answer is `unsupported`.
- The patch is told a yes is awaited. An approving phone, paired with a code from `--approver-code HOME`, is shown what waits when it says hello, and sends back yes or no. The answer goes to that phone, and to the patch that asked the next time it says hello (held in memory only, the latest five, so a restart drops them; kept while the patch has no screen, speaker, light or buzzer that works). A patch cannot approve; an approving phone cannot ask for things.
- Undo takes back the last change of that patch, whether a phrase made it or a job. For a job it takes back every change that can be, and names what stays.
- An online engine serves only a trial home: a data folder that was empty when `--make-trial` marked it (APP-1). Prices are required so the cost limits work.
- Settings: `HOMIE_ENGINE` (`off` or a provider listed in `harness/adapters/engine_metadata.py`, passed via `load_settings(..., engine_kinds=...)` / `load_engine(..., kinds=...)`), `HOMIE_ENGINE_MODEL`, each selected provider's own required keys, `HOMIE_ENGINE_PRICE_IN` and `_OUT` (rupees for a million tokens), `HOMIE_ENGINE_DAY_COST`, `HOMIE_ENGINE_TOTAL_COST`, `HOMIE_ENGINE_PROFILE`. `HOMIE_MCP_SERVERS` (`name=http://address`, comma separated, each name once, with no user, query or space; a wrong one stops the start even while the engine is off).
- Validate all startup manifests before installing any. Refuse repeated item IDs and repeated ability IDs within one item (016 R13).
- Switching on an item prints, for each tool ability, the facts the owner is accepting.
- Each step of a job, and each turn of the engine with its rounds, tokens, cost and time, is in [the log of requests](#the-log-of-requests), with no words anyone said.

## The log of requests

Built from [spec 013](../../specs/013-request-log/spec.md). It covers known phrases and the engine's jobs.

- Each request writes a line when it arrives, is understood, is allowed or refused, has run, is answered, and when the answer went out or was lost. They share a trace, and so does a repeat of the request (`harness/app/request_log.py`).
- A job's lines have the trace of the request that asked for it, also when a person says yes an hour later. The yes is a request of its own, and so is undo.
- A yes and a request never share a trace, even when a phone gives both the same id. A message without a usable id has a trace of its own.
- A crash is logged with the error's name and its line of code, never its text.
- `--log problems`, `--log all` or `--log TRACE` shows the lines and stops. It needs the server's settings and changes nothing.
- A log that is slow, full or broken never changes an answer.
- Every way to get an answer, and everything that happens at the door, is in the log. A new one fails `harness/app/test_request_log_complete.py` until it is. No part prints a line of its own; only the owner's commands write to the output.

## Undo and first run

- Undo takes back the last new change that the same patch made with the same item. The runtime keeps that receipt in the home's own store, so it survives a restart and goes when the home is erased. A duplicate add, another patch's add, a list read or a late repeat of the patch's own older request never moves it. Receipts are opaque.
- The runtime keeps, for each patch and item, a short list of noted receipts, newest last and at most 20, in the home's own store (`harness/app/undo_notes.py`). A new add is noted before it is saved. If that note cannot be written, nothing is saved and the answer is the item's failure reply. If the add then saves nothing (a duplicate, a refusal or a failure), its note goes again. After a time-out the add may have been saved, so the note stays. A repeat of a request whose entry is already saved changes no note, so a retry after a lost answer is still undone by the next undo.
- Undo takes the newest noted receipt whose entry is in the undo's collection now. It passes over a note for a change that is not there, such as an add cut off between its note and its save, so undo still takes back the last change that was saved. Before the undo runs, its target is marked taken; if that cannot be written, nothing is undone. Undo stops at a taken note whose entry is gone, so a repeat of the undo, or of an add after its undo, never reaches back to an older change. A single receipt written by an earlier version is read as a list of one note.
- An entry is refused before anything is saved when it is longer than one list line of `homie.answer/1` (200 characters) or would make one of its replies longer than the spoken limit (300). The answer is `failed` with "That is too long to save." in English, Hindi or Marathi (English for other languages). A list read cuts a longer value saved by older data to 199 characters and "…", so showing the list never fails. A list longer than one answer's 100 lines shows its first 99 and a last line saying how many more there are ("and N more", Hindi "और N अन्य", Marathi "आणि आणखी N", English for other languages). A patch with a speaker and no screen hears the first entries, up to three that fit the spoken limit, and how many more; when not even one fits, it hears the count.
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
- `HOMIE_PATCH_PORT` opens a second, encrypted door for patches. The start prints its port and its fingerprint, which a patch checks before it sends anything. Without the setting there is no such door (020 R4)
- `--codes N` prints N pairing codes for each home named. `--setup` makes the key file and stops.
- The stored data is opened before the key's mark is first recorded, so a wrong key can't lock out the right one.

## Testing

Start it for real in each setup.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
