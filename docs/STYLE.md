# One way to write Homie code

Code from any person or agent should read as if one careful person wrote it. Where a machine can check a line
below, it does. The reviewer checks the rest, on every pull request.

## Checked by `./check`

- Formatting, import order and naming (ruff). Strict types (pyright).
- A docstring on every module, and on public classes and functions outside tests.
- Absolute imports only. No `assert` outside tests. No commented-out code.
- No catching every error silently, no unsafe calls, no naive dates, paths through `pathlib`.
- True/false settings are passed by name.
- Files stay under 400 lines and functions under 60. Every line and branch of server code is run by a test.

## Checked by the reviewer

### Shape

- The core knows no item, household, device, vendor or example. A new use is an item or an adapter.
- Outside things (storage, time, network, model, speech) are reached only through a port, and each port has a fake.
- A port's contract test is run against the fake and the real adapter, and fails for a broken one.
- One job per module. No layer until two real uses need it. No setting nobody sets.
- The same idea has the same name everywhere, from the [shared vocabulary](VOCABULARY.md).

### Failures

- Every request gets exactly one answer, including when something inside fails.
- A message says what really happened: never "saved", "sent" or "erased" unless it was.
- Work that must happen together is saved together.
- Outside input is checked for type and size before use. Errors name what to fix and hold no private data or keys.
- Waiting on anything outside has a time limit. A repeat of a request does not do it twice.

## Scenarios every change is tested against

Write a test for each one that applies, and say why the others don't.

| Kind | Cases |
|---|---|
| Ordinary | The promised behaviour, in every language it claims |
| Input | Missing, empty, extra, wrong type, too large, two spellings of the same letters |
| Homes | Two homes set up differently and mixed together; two people in one home |
| Patches | Each kind, a part missing, two patches using the same request id, a removed patch |
| Time | Expiry, the same instant twice, requests at the same time, a repeat after a time-out |
| Failure | Storage full, busy or damaged; failure half way; an outside service that hangs |
| Restart | Stop during a write, then check keys, items, lists, undo and erasure |
| Abuse | Guessing codes or keys, using another home's or item's id, one home slowing another |

A test must fail when the behaviour it names is broken. The reviewer breaks the code on purpose to see this.
