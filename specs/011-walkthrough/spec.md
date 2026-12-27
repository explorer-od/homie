---
id: 011
title: A walkthrough of Homie that anyone can open and explore
status: draft
owner_approved: 
folders: [docs, tools/boundaries.json, contracts/generated/SPEC.md, harness/adapters/SPEC.md, harness/app/SPEC.md, harness/ports/SPEC.md, harness/runner/SPEC.md]
contracts: none
risk: Critical
---
# 011 · A walkthrough of Homie that anyone can open and explore

## Why
"What really happens when I say that the shampoo is over?" A new contributor has to read fifty SPEC.md files and a
hundred classes to find out. The owner asked for an interactive 3D walkthrough on 27 December 2026, and then for it to
be in this repo, in a folder of its own.

Risk is Critical only because the folder map in `tools/` gets one new entry. No server code changes.

## What will be true afterwards

- **R1** One command must build the page from the files in the checkout, changed ones included, and show it to this
  computer only. After the first time it must work offline. The page must name the branch, commit and changed files.
- **R2** Every folder, module, class, function, contract, setting, stored table and rule must open in the page, down to
  its code. Every link must lead somewhere. A build with a broken link stops.
- **R3** Values must come from Homie's own code, run with Homie's own stand-ins. Where a script plays the AI, or a shop
  is pretend, the page must say so.
- **R4** A sentence written by hand must name its place in the code. If that place is gone, the build must say so and
  the page must mark the sentence as out of date.
- **R5** No key may be kept in a recording beyond its first four letters.
- **R6** Outside files must be fetched at one fixed version and refused if their checksum differs.
- **R7** What isn't built must be marked so.
- **R8** A person must be able to type a request on the page and get the answer of the code in their folder, as its files
  are at that moment. The page must say what stands in for the real server.
- **R9** One command, and one button on the page, must play every recorded run on that code and show expected against
  actual. Expected comes from specs and skill files where they say so, else from a recording of a named commit. A known
  fault must show as one, never as passed.
- **R10** Only the page on the same computer may ask for a run.
- **R11** Update the walkthrough, its evidence and its tests in the same change whenever behaviour, configuration,
  contracts, permissions, dependencies or plans change. Review affected claims during every PR, including changes
  that touch only application code. Use the [walkthrough rules](../../docs/walkthrough/SPEC.md#rules).
- **R12** Each scene must show the trigger, actors, data read, decisions, side effects, final state and user-visible
  outcome. Show what ran, which parts were simulated, what failed and what still needs building. Let the reader
  open each step's implementation, test and latest result directly from the step.
- **R13** Generate a coverage summary from the evidence for the displayed checkout. Show verified, failed, stale,
  untested and planned counts with links to the affected claims. Show run time, revision and local changes.
  A saved page must identify the snapshot it describes. Reopening a prior build after a change must flag stale evidence.
- **R14** Everything in the page must carry one name and one number, the same in every view. A name is Homie's own term
  with a short plain meaning.
- **R15** Each step and each inner part must say in plain sentences what it does. Each step must also say why it exists
  and what comes next.
- **R16** The page must always show where the reader is and at which step. Going up, sideways, back and on must take one
  press. A guided way must lead one request through all layers.
- **R17** The walkthrough must stay small enough to maintain: no unused or repeated code, and a check that finds it.

## Acceptance tests for continuous verification

| Change | Required result |
|---|---|
| Change a reply and regenerate all recordings | The independent expected reply still catches the regression |
| Allow a second patch to undo the first patch's addition | The test fails on the unauthorized change even if the final list later looks correct |
| Keep a function name and change its behaviour | The previous result becomes stale until a fresh run passes |
| Remove a test, skip it or break the Docker run | The affected claim loses verified status and the verification check fails |
| Implement one step of a planned purchase | Only the step covered by passing tests can gain verified status |
| Switch to a different checkout with the same commit and local edits | Check the actual file contents before reusing evidence |

## Verification scope

The [validation guide](../../docs/walkthrough/README.md#keep-it-true) says how each kind of claim is proved, and what no
test here can prove. A claim that nothing proves is shown as unproved, or removed. Room animations and the proposed cart
approval illustrate a design. Only the price lookup is exercised, against a pretend shop.

## Examples

| Given | When | Then |
|---|---|---|
| A fresh clone | `docs/walkthrough/open` | The page is built and its address is printed |
| A function gets a new name | The page is built again | The new name shows, and sentences about the old one are listed |
| A fetched file differs from the approved one | The page is built | The build stops and names the file |
| The lists skill's answer has other words | `docs/walkthrough/open check` | The run fails, with the expected and the actual words |
| A wrong key must be refused, and is | The check runs | That run passes |

## Not included
The page is not part of the server or its container image. The tests behind its claims run with `./check`, so a change
to Homie that makes a claim untrue fails there. It is not a design document, and it proves nothing about real speech, a
real device, a real AI model or a real shop. No firmware is in the repo, so the steps inside a patch are sketches,
marked so.

## Privacy and safety
Invented homes and people only. The page is shown to this computer only, and asks no other server for anything.

## Dependencies

| What | For | Version | Licence | Where it goes |
|---|---|---|---|---|
| [three.js](https://github.com/mrdoob/three.js) | Drawing in 3D | 0.187.0, by checksum | MIT | Fetched by the build, never committed |
| Anek Devanagari and Fira Code, from [Fontsource](https://github.com/fontsource/fontsource) | Lettering, Marathi and Hindi included | 6.0.0, by checksum | OFL-1.1 | Fetched by the build, never committed |
| [jsdom](https://github.com/jsdom/jsdom) | The optional check that presses everything | 31.3.0, by lock file | MIT | Fetched by `npm ci` for that check only |

To remove them, delete `docs/walkthrough`. Nothing else uses it.

## Questions for the owner
Approving this spec also says yes to these.

1. The folder is `docs/walkthrough`. The checks refuse page code (`.js`) anywhere else.
2. The recorder may use five Homie folders. Nothing in Homie may use the walkthrough.
3. The dependencies above.

## How we'll know
The folder's tests pass. Its own check presses everything and finds no dead link. A person opens the page and can tell
why "Shampoo is over" never reaches the AI.
