# Inside Homie: a walkthrough you can open

An interactive 3D page that shows what Homie does with a request, from the patch in your hand down to the line of code.

**State:** the parts it shows are read from this repo. What isn't built is marked so. The page has been checked by
script, and not yet in a real browser by its builder.

## Open it

From the top folder of the repo, with [uv](https://docs.astral.sh/uv/) installed:

```sh
uv run python -m docs.walkthrough serve
```

It builds the page in a few seconds, then prints an address to open. The first build fetches three.js, about 5 MB.
After a change to Homie, or a `git pull`, build again and reload the page:

```sh
uv run python -m docs.walkthrough build
```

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
| `page/` | The page itself: plain JavaScript and CSS, no build step |
| `check/` | Presses everything in the built page |

`build/` is made by the build and never committed.

## Keep it true

If the build prints `CHECK THIS SENTENCE`, the words that sentence points to are gone from Homie's code. Read the new
code, correct the sentence in `words/` and build again. Until then the page marks it as out of date.

To press everything in the built page, with Node 22 or later:

```sh
cd docs/walkthrough/check && npm ci && npm run check
```

## What it uses

[three.js](https://github.com/mrdoob/three.js) 0.187.0 (MIT licence) draws the pictures. The build fetches it from the
npm registry and refuses it if its checksum differs. The page asks Google Fonts for two typefaces and works without
them. The check uses [jsdom](https://github.com/jsdom/jsdom) (MIT licence).
