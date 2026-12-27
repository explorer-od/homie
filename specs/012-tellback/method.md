# Tellback: the method and the format

**State:** draft, for [spec 012](spec.md). It names no programming language. A first version has tried the checks,
the questions, the map and the review page on Python projects. The loop itself has not yet been used on a real change, and
parts marked "not tried" are only written down.

## The loop
1. **Say.** A person writes one plain message.
2. **Fill.** AI fills in the six fields from the message, the code and the rules. It asks only for what none of these answers.
3. **Build.** Tests first, then code. Nothing is committed while a field is empty.
4. **Look.** The person opens the review page and answers in plain words. The fields change first, then the code and tests.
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
| Proof | Which test shows each line above? It is the last column of every table |

"Nothing" is an answer, if it says where that comes from. Each line carries one source:

| Source | Means | What the program checks |
|---|---|---|
| `you: "…"` | The person said it | The words are in the quoted message |
| `rule: ITM-3` | An existing rule says it | The rule exists |
| `code: path` | The code already does it | The file exists |
| `assumed` | AI chose it | It is shown first on the page |

**What a program can't tell:** whether the quoted message is really the person's, whether the quoted words support the line,
whether a test proves its line, and what nobody thought to write. The page puts these in front of a person. An AI can't
hide an assumption by leaving it out, because the program asks its own questions.

## Questions the program asks by itself
A new outside package, stored data, a setting no document names, a limit no test names, an error caught without saying which,
something kept in memory that only grows, a new way in, or a message field with no example. Each must be named in one of the six fields.

## What it reads from a project
| It finds | From |
|---|---|
| A part and its purpose | A folder with code, and the first sentence of its `SPEC.md` or `README.md` |
| Allowed links | A `May use:` line in that document |
| A rule | A table whose first column is `Rule` |
| A rule's tests | Test names that start with the rule: `test_itm3_…` |
| A message format | `*.schema.json`, with examples named `valid-…` and `invalid-…` |
| Unit, integration or end to end | How many parts a test file uses, and whether it starts the program |
| Built or not | Whether there is code, and whether each rule has a test |

A project with none of these still gets a map. What is missing shows as a gap.

## The project's own folder, `.tellback/`
Everything in it is written by people, and each file is optional. *(The folder and its files are not tried yet.)*

| File | Holds | Refused |
|---|---|---|
| `types.toml` | Kinds of parts and links: name, plain meaning, icon, and how to spot one | An unknown field or type, a type that finds nothing |
| `words.toml` | The project's word, its plain meaning, and words not to use for it. Or the path of a table that has them, such as Homie's vocabulary | A word with two meanings, a word on the "not to use" list |
| `icons/` | One small `.svg` picture per name | A missing icon, a script or web address inside it, over 20 KB |
| `overrides.toml` | A gap's name and the reason it is accepted | No reason, a gap that is gone, a map that disagrees with the code |

```toml
# types.toml
[patch]
means = "A device in a room that listens and shows"
icon = "patch"
folder = "patch/*"        # or: file, name, table, package. These five are all the ways to spot a type
```
**Adding a kind later:** a kind is one file and one schema that lists its fields. The program reads and checks any kind that
has a schema, so a new one needs no change to how the map is made. Only a new way to draw needs new code.

Two words for one thing are caught only when one of them is on the "not to use" list. A program can't know that they mean the same.

## The map's format, `tellback/1`
One JSON file that every view and check reads. It has a published schema, and it only changes by adding.

| Key | Holds |
|---|---|
| `about` | Project, commit, languages, counts |
| `parts`, `links` | What there is, its purpose and state, and who uses whom |
| `rules`, `tests`, `contracts` | What must hold, what shows it, and the messages between parts |
| `questions`, `gaps` | What the program asks, and what is missing |
| `change` | Two commits compared, and the six fields |
| `runs` | What the tests did, step by step |

## The commands
| Command | Does |
|---|---|
| `tellback map` | Draws the codebase and opens it |
| `tellback review 67` | Draws a pull request, runs its tests and opens the page |
| `tellback check` | Everything the hook and CI refuse. `--changed` reads only changed files *(not tried)* |

## Approval
A person approves in GitHub, after looking at the page. A delegation is a line in the change's file: who gave it, to whom, for
what and until when. The check refuses an expired one, or a change outside its scope. *(Not tried.)*

GitHub can require an approval, but it only sees accounts. **If AI works through the owner's own account, GitHub can't tell
them apart,** and it won't let an account approve its own pull request. Enforcing this needs an account for AI. Nothing can
show that a person really read the page.
