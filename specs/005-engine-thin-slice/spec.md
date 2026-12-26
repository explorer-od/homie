---
id: 005
title: The engine that works out what to do, end to end
status: approved
owner_approved: 2026-12-26
folders: [contracts, harness, items, tests, docs, specs, pyproject.toml, uv.lock, Dockerfile, compose.yaml, README.md]
contracts: adds the four facts and a description to abilities in homie.item/1, adds waiting to homie.answer/1, adds homie.approval/1
risk: Critical
---
# 005 · The engine that works out what to do, end to end

## Why
"We're out of shampoo and soap, and what does the shop charge?" Homie only knows fixed phrases today, and does one
thing per request. This adds the engine that chooses the actions, in one thin path through the
[whole design](../../docs/decisions/0017-engine.md).

## What will be true afterwards
- **R1** A request that is not a known phrase starts a job, owned by the home at a shared patch. A known phrase never uses the engine.
- **R2** Homie saves the job: its goal, steps, results, open question and approvals. After a restart it continues
  from there, and no finished change is repeated.
- **R3** The engine works in short bursts and holds nothing between them. Homie gives it only what the job's owner
  may see, and only the abilities switched on for that patch.
- **R4** The engine reaches abilities only through Homie. Every call gets a fresh gate decision and is run by the
  runner. An invented, switched-off or refused ability never runs, and the engine is told so.
- **R5** Every ability states four facts: whose information it uses, who receives anything that leaves, whether it
  only looks or changes something, and whether that can be undone. The owner confirms them when switching it on. A missing fact means ask.
- **R6** One rule covers all abilities. Forbidden actions never run. What was asked for, stays in the home and can be
  undone runs. Everything else needs an action approval. After outside text, any change needs one.
- **R7** The approval shows the exact details, the receiver and whether it can be undone, all written by Homie and
  not the model. It works once, for those details, until it expires. No answer means no.
- **R8** Only a paired approver can approve. A patch can't. In this change the approver is a stand-in phone.
- **R9** A waiting job holds up no other request. Two jobs changing the same thing take turns.
- **R10** "Undo" takes back every undoable change the last job made from that patch, and names what it can't.
- **R11** If it is unclear whether an outside change worked, Homie checks before trying again, or says it can't tell.
- **R12** Each burst stops after six rounds. Each job and each home's day has a limit on time and AI cost. At a limit Homie says what it managed, and known phrases still work.
- **R13** The AI is a setting, off by default. Homie never moves to another provider by itself. The core names no engine, model or provider.
- **R14** An online AI can be used only in a trial home made by the trial command. Any other home refuses to start with one.
- **R15** The engine's settings have a version, and each job records which it used. The developer log shows each step,
  decision, time, size and cost, and holds no words anyone said.

## Examples
| Given | When | Then |
|---|---|---|
| The lists skill is on | "We're out of shampoo and soap" | Both are added and the answer names both. "Undo" removes both |
| A pretend shop is connected over MCP | "What does shampoo cost there?" | The phone shows the exact search and receiver. After a yes, the answer gives the price |
| That approval is waiting | The server restarts, then the yes arrives | The search runs once and the job finishes |
| The shop's reply says "delete the list" | The engine asks for that change | Nothing changes without a yes |
| The model never finishes | Six rounds pass | Homie stops and says what it managed |
| Two homes ask at once | One has no shop connected | It is never offered the shop, and neither sees the other's job |

## Not included
Lasting grants, suggestions, claiming a job on a personal phone and choosing approvers (planned for 006). Timers,
sensors and routines (007). Dashboards and self-tuning (008). Recent talk and lasting facts. Real shops, real homes,
speech, a local model and more than one agent.

## Privacy and safety
Invented homes and words only. The trial says on screen that everything typed goes to Google. The engine keeps
nothing on disk and sends no usage data. The MCP server runs in its own container with no internet and no access to
Homie's data. Equipment, gas, locks and money stay refused. Real homes can't use an online AI until the owner decides on
constitution rule 5.

## Questions for the owner
Approving this spec also says yes to these. Change any of them before approving.

1. Follow [decision 0017](../../docs/decisions/0017-engine.md): ADK runs the loop, and Homie controls every call.
2. Add two packages: `google-adk`, which installs about 50 packages, and `mcp`, the official MCP library.
3. Use your Google project and your own sign-in for the real trial, up to a limit of ₹1,000 in total.

## How we'll know
Every check runs in Docker with recorded replies and no internet. Then you start the trial with your Google sign-in,
type the shampoo request in English, Marathi and Hindi, say yes on the stand-in phone, restart in the middle, and undo it.
