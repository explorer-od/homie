# Inside Homie: a walkthrough you can open

An interactive 3D page that shows what Homie does with a request, from the patch in your hand down to the line of code.

**State:** the parts it shows are read from this repo. What isn't built is marked so. The page has been checked by
script, and not yet in a real browser by its builder.

## Open it

From the top folder of the repo:

```sh
docs/walkthrough/open
```

It builds the page from the files in your folder, changed ones included, and prints an address to open. It needs
Python 3.13 and pydantic, as Homie does. If your computer lacks them, [uv](https://docs.astral.sh/uv/) fetches both
for this command alone. The first time it also fetches three.js and two typefaces, about 6 MB, and checks them against
fixed checksums. After that it works offline. It needs no Docker and no account, and only this computer can open the
page.

After a change to Homie, stop it with Ctrl+C and start it again. The branch, the commit and the number of changed files
stand at the top of the page. If the port is taken:

```sh
docs/walkthrough/open --port 9000
```

## Run the Homie in your folder

**Run your homie**, at the top of the page, has two parts.

- **Try a sentence:** choose a patch, type what somebody says, and Homie's code in your folder answers. You can also
  break the home first: a full disk, a skill switched off, a phrase that can't be read. Then follow your own sentence
  through the machines, step by step.
- **Check this checkout:** plays 94 recorded runs on your folder's code and shows expected against actual. Each run is
  passed, changed, failed or a known fault, and names the first step that differs.

Both use the files as they are at that moment. The same check works without the page, and exits with 1 if a run failed
or changed:

```sh
docs/walkthrough/open check
```

What is expected comes from the specs, SPEC.md files and skill files where they say so
(`words/promises.json`). Everything else is what one named commit did (`expected.json`). After a change that is meant,
commit it, then keep the new behaviour with `docs/walkthrough/open record` and look at the difference before you commit
that file.

This is not the whole server. A store in memory stands in for the encrypted database, direct calls for the web server, and a
script for the AI. The real server parts run in Docker, with `tests/standins/local.sh`.

## What you see

| Layer | Shows |
|---|---|
| Real life | A home with four patches and 16 scenarios, each marked as working, partly built, designed or open |
| Touchpoints | Every way in and out: patches, phone, computer, web door and tool servers |
| Inside | The machines a request passes, the departments they belong to, and the loop of an AI job |

Click a thing to see what it got, did and passed on. Double-click to go inside, down to its code.
[NAVIGATION.md](NAVIGATION.md) explains how the page is put together.

## What is real

- Every folder, class, function, contract, setting and rule is read from the repo at the commit the page names.
- Values come from Homie's own code, run with Homie's own stand-ins and watched from outside.
- A written script plays the AI, and the shop is the pretend one from `tests/standins`. No model and no shop is asked.
- Nobody has written the patch's program yet. The steps inside a patch are sketches, marked so.

## How it is made

| Folder | Holds |
|---|---|
| `make/` | Reads the repo: the map of the code, the inner parts of each function, the machines and the flows |
| `record/` | Runs Homie with its stand-ins and keeps every call |
| `words/` | Sentences written by hand. Each names its place in the code with `file` and `find` |
| `expected.json` | What one named commit did in every run, for the check |
| `page/` | The page itself: plain JavaScript and CSS, no build step |
| `check/` | Presses everything in the built page, and runs Homie from it |

`build/` is made by the build and never committed.

## Keep it true

If the build prints `CHECK THIS SENTENCE`, the words that sentence points to are gone from Homie's code. Read the new
code, correct the sentence in `words/` and build again. Until then the page marks it as out of date.

To press everything in the built page, with Node 22 or later:

```sh
cd docs/walkthrough/check && npm ci && npm run check
```

## What it uses

[three.js](https://github.com/mrdoob/three.js) 0.187.0 (MIT licence) draws the pictures. The typefaces are Anek
Devanagari and Fira Code, from the [Fontsource](https://github.com/fontsource/fontsource) packages 6.0.0 (SIL Open Font
License). The build fetches all three from the npm registry and refuses a file whose checksum differs. The check uses
[jsdom](https://github.com/jsdom/jsdom) 31.3.0 (MIT licence).
