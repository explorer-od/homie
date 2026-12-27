# Tellback: the method and the format

**State:** it belongs to [spec 012](spec.md), which is approved. It names no programming language. A trial in Python has shown the map, the recorded
scenarios, the health of the parts and a first review page on Homie. The loop itself has not yet been used on a real change, and parts
marked "not tried" are only written down.

## The loop
1. **Say.** A person writes one plain message.
2. **Fill.** AI fills in the six fields from the message, the code and the rules. It asks only for what none of these answers.
3. **Build.** Tests first, then code. Nothing is committed while a field is empty.
4. **Look.** An independent reviewer, another AI model for Critical folders, tries to break the change: restarts, two at once,
   broken input, values at the limit, two homes. The person opens the review page, reads what the reviewer found, and answers in
   plain words. The fields change first, then the code and tests.
5. **Keep.** After the merge, lasting rules move to the folder's own document. The six fields stay as a record.

## The six fields
One short file per change. It opens with the person's message, quoted as they wrote it.

| Field | The question it answers |
|---|---|
| Want | What happened before, and what happens now? |
| Examples | One that works, one that is refused, one that breaks |
| Failure | What does the person see when something it needs is missing, slow or wrong? |
| Touches | Which data, permissions, message formats, limits and outside services? |
| Must not change | What has to stay as it is? |
| Proof | Which test shows each line above, and is it only **tested**, or **proven** by breaking the code? |

"Nothing" is an answer, if it says where that comes from. Each line carries one source:

| Source | Means | What the program checks |
|---|---|---|
| `you: "…"` | The person said it | The words are in the quoted message, and the page shows them beside the line |
| `rule: ITM-3` | An existing rule says it | The rule exists |
| `code: path` | The code already does it | The file exists |
| `assumed` | AI chose it | It is shown first on the page |

**What a program can't tell:** whether the quoted message is really the person's, whether the quoted words support the line,
whether a test proves its line, and what nobody thought to write. The page puts these in front of a person. An AI can't
hide an assumption by leaving it out, because the program asks its own questions.

**A small change needs no file.** When every scenario goes the same way as before, with the same log lines and message formats,
nobody is asked to explain anything. *(Not tried.)*

## Questions the program asks by itself
A new outside package, stored data, a setting no document names, a limit no test names, an error caught without saying which,
something kept in memory that only grows, a new way in, or a message field with no example. Each must be named in one of the six fields.

## What it reads, and what a person writes
**The code says what exists, a real run says what happens, and a person says only why.** The page shows which of the three it is.

| It finds | From |
|---|---|
| A part and its purpose | A folder with code, and the first sentence of its `SPEC.md` or `README.md` |
| A rule | A table whose first column is `Rule` |
| A message format | `*.schema.json`, with examples named `valid-…` and `invalid-…` |
| Names, links, checks, limits and errors | The language's reader |
| Order, values, what was saved, log lines | A run of the project's own tests |
| Which tests reach a part | The same run, not the names of the tests |

A person writes only what neither can know:

| Where | What |
|---|---|
| A part's document | Its plain `Name`, if the folder's name isn't enough |
| A test file that plays a scenario | A title, and `Scenario` with a short name |
| Each of its tests | A title in plain words, and a `Kind`: works, refused, breaks, again |

Who asked, what they said, what came back and what is there afterwards are read from the run. The run is held against these notes. A test that calls itself "refused" where nothing was refused fails. A project with none of
this still gets a map. What is missing shows as a gap, and what can't be seen says so.

## Runs
- **Real parts only.** A scenario runs on the real server, the real store, the real clock and the real log. A test that puts a fake in
  their place is refused as a scenario. What can't be played that way is listed as not shown.
- **Three things side by side.** What was asked, what was answered, and what is really there afterwards, read from the store in a
  second look, also after a restart.
- **Logs are part of it.** The page shows the lines that the program itself wrote, read from its own log, and no others. A route with
  no line says "No log exists". Something saved, sent or failed without a line is a warning, and so is a private value in a line.
- **Old runs don't count.** Each run remembers the code it used. When that code changes, the run is marked as old until it runs again.
- **No trace in the code.** The recorder sits outside the project. How much the log says is a setting of the log.

## Health
For each part the program looks for the places in the code that deal with a question: wrong input, not allowed, something breaks,
too slow, trying again, the same thing twice, two at once, too much, stopped half way, taking it back, private data, log and speed.

| State | Means |
|---|---|
| Proven | Tests reach every place, and breaking each one in a copy made a test fail that passes without the fault and uses no stand-in |
| Only with a stand-in | A test noticed, but it puts something else in the place of a real part |
| Tested | Tests reach it. Nothing was broken yet |
| Not noticed | A place could be broken and every test still passed |
| No test | The code deals with it, and no test goes there |
| Only promised | The document says it, and no place in the code was recognised |
| Nothing found | Neither says anything about it |

A question can be marked as not applying, with a reason. Open questions about lost data, private data or permission always ask for
attention. One fault is tried at each place, so "proven" says that a test watches it, not that every mistake there would be caught.

## Languages
A reader finds names, links, checks and tests, and a recorder follows a run. Both hand the core the same small records, so it never sees
the language. Python has both. A language with neither still gets folders, documents, rules and test results from JUnit's format,
which most test tools can write. *(No second language has been tried with the current version.)*

## The project's own folder, `.tellback/`
Everything in it is written by people, and each file is optional.

| File | Holds | Tried |
|---|---|---|
| `areas.toml` | What the parts are for, in groups | Yes |
| `types.toml` | Which calls save or send, where the log is, and the kinds of scenario with what each must show | Yes |
| `levels.toml` | What makes a test a unit, integration or end to end test | Yes |
| `languages.toml` | How each language's tests are run | Yes |
| `icons.toml` | Small pictures | Yes |
| `look.toml` | Colours, fonts, sizes, shapes. A setting that makes text hard to read is refused | Yes |
| `skips.toml` | Gaps and questions that are accepted, each with a reason. They show as warnings | Yes |
| `words.toml` | The project's words, their plain meaning, and words not to use | No |

Warnings, assumptions, failed tests and faults that nobody noticed have no setting, so a look can't hide them.

**No notes at all?** The map is made from folders, code, message formats and tests. An AI may propose notes, and `tellback check` holds
them against the code, but a note that fits the code can still be wrong. So it counts only when a person takes it. *(Not tried.)*

**Later:** more kinds of checks beside health, chosen and changed by the person who uses it. *(On the roadmap, not in spec 012.)*

## Secrets
A value is hidden everywhere once its name says that it is a secret, also inside a text or a log line, and `[redacted]` stands in its
place. Values from the environment go the same way. An export is searched for what looks like a key before it is written. *(Values that a
program reads from its own key files are not covered yet.)*

## What Tellback can't do
| Limit | What to do about it |
|---|---|
| A quote can be real and still not support the line | It stands beside the line, and the independent reviewer checks the meaning |
| It shows what tests play. What nobody thought of is missing | Never judge from the page alone. The reviewer looks for what isn't there |
| A log line can say "saved" when nothing was | Look in the store itself |
| Watching a run changes its timing, and it can't see inside a C library or another container | The same tests also run unwatched. The page shows what went in, what came back and what the store holds afterwards, and marks where it couldn't look |
| Folding can hide a risky file | Critical folders are never folded |

## The commands
| Command | Does |
|---|---|
| `tellback open` | Opens the live page |
| `tellback review 67` | Compares a pull request with what it changes, and opens the page *(first version)* |
| `tellback health` | Runs all tests, and breaks what changed |
| `tellback check` | Everything the hook and CI refuse. `--quick` does only what takes under a second *(not tried)* |
| `tellback export FILE.html` | Saves a copy to send or keep |

## Approval
A person approves in GitHub, after looking at the page. A delegation is a line in the change's file: who gave it, to whom, for
what and until when. The check refuses an expired one, or a change outside its scope. *(Not tried.)*

GitHub can require an approval, but it only sees accounts. **If AI works through the owner's own account, GitHub can't tell
them apart,** and it won't let an account approve its own pull request. Enforcing this needs an account for AI. Nothing can
show that a person really read the page.
