# harness/adapters

The real things behind the plugs, such as SQLite, a speech service or an MCP connection.

| | |
|---|---|
| Level | **Standard** |
| Proof needed | 100% of lines run, 70% of deliberate bugs caught |
| Who approves a change | Another agent |
| State | Built (SQLCipher store; log file: one a day, written by a thread of its own, 14 days kept; web server: a connected patch or phone hears each waiting thing once, from its hello on; a phone hears that a question it shows has closed; one connection that breaks never cuts off another; ADK engine: the session is held in memory for one burst, the libraries are kept from logging, and only Homie performs a call; MCP tool connection: a tool takes one text argument, `value`, and replies with text; any failure after the request left is reported as not known, never as not done; at most five pages of a server's tool list are read; a cut reply says so; the libraries that would log addresses or words are silenced) |

The rules of [harness](../SPEC.md) apply here too.

## Owns

- One subfolder for each real connection
- Turning a vendor’s errors into the port’s named errors

## Must never

- Contain a rule about homes, people or permission
- Import a core part
- Import another adapter

## Boundaries

- **May use:** [contracts/generated](../../contracts/generated/SPEC.md), [harness/ports](../ports/SPEC.md)
- **Used by:** [harness/app](../app/SPEC.md)
- **What others see:** Each one implements a port.

Anything not listed is refused by the boundary check. To add a line, change this file in an approved spec.

## Rules

| Rule | What must hold | How the test tries to break it |
|---|---|---|
| ADP-1 | Every adapter passes its port’s shared test set. | Run the same set against each adapter |
| ADP-2 | Keys never appear in an error, log or record. | Plant a key, break the connection, search |
| ADP-3 | Each vendor’s library is used in one adapter only. | Scan imports |

## When things go wrong

| If | Then |
|---|---|
| The service changes its replies | Fail with a clear error. Never guess the shape |
| The disk is so full that a home's file can't be opened the usual way | Open it for one connection at a time, which needs no room. Reading works, also what a power failure left beside the file, and a save fails as "full" |
| A stored file was written by an earlier version | Upgrade it in place before serving it. A layout the adapter does not know is refused with a named error when it is opened |
| A log line can't be written | Write it to the server's own output, and say in the next line of the file how many are missing |
| The disk is so slow that the log's queue is full | The caller goes on. The newest lines that found no room go to the server's own output once the disk moves again, and every one is counted |
| A patch connects through its encrypted door | Show the one certificate kept in the data folder, whose key the main key encrypts. Offer pairing, the live connection and health, and nothing for browsers. An identity that can't be read stops the start and is never replaced, because every patch would refuse a new one |
| A start must prove the main key before it writes | Open the named homes' files read-only, as immutable, so that no file is made or changed whatever the key; a file that does not open is a named error |
| A browser opens the phone page or connects over WebSocket | Serve static files strictly inside `page_dir` with the strict CSP header, refuse foreign `Host` or `Origin` headers (while allowing devices with no `Origin`), and read the WebSocket token from `homie.v1` + `homie.token.<token>` replying with `homie.v1` only and never logging or echoing the token |

## Testing

Recorded replies in normal checks. The real service only in the nightly run.

An adapter that prints, or keeps a log of its own, fails `harness/adapters/test_log_complete.py`. It names a failure by raising it, and the log of requests tells it.

## Changing this file

Add a rule with the next free number. Never reuse or renumber one, because tests name them. A rule that no longer applies stays, marked "withdrawn", with the spec that withdrew it.
