# 0017 · One replaceable engine runs the loop, and Homie controls every call

**State:** proposed · **Scope:** harness, items, contracts · **Decision owner:** project owner

*The owner chose this direction in conversation on 26 December 2026. Nothing here is built.*

## Collision check

Key: harness.orchestration. The unmerged draft 0016 answers the same question: there Homie schedules the steps and an agent framework only proposes them. Accept one of the two. This record keeps 0016's phone approval, narrow access for shared patches and durable jobs. It changes only who runs the loop. It builds on [0011](0011-python-core.md) and [0012](0012-simple-extensions.md), and fits the unmerged proposal 0015 on Gemini. Rules PLA-1, PLA-3, PLA-4, GATE-1 to GATE-7 and RUN-1 stay.

## Need

The engine is the centre of Homie. It must use skills, MCP tools and services, wait hours for a yes, and serve many homes with several people in each. No use may need its own code in the core.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| Keep one request and one action | Fails the need | Built today | Lowest | None |
| Homie runs the loop, a framework proposes one step | Meets them | A [small trial](#what-was-tried) stopped ADK before a step ran | We build what frameworks already have | Low |
| **A framework runs the loop, using only abilities that Homie guards** | Meets them if it has no other way to act | [Small trial](#what-was-tried) | About 50 packages for ADK | Low, if the core never imports it |
| A framework also keeps the jobs and connects to tools | Fails. Calls would pass the gate by, and it would hold keys | [ADK can repeat a tool on resume](https://adk.dev/runtime/resume/) | Lowest to build | High |

## Proposal

Five general ideas cover every use:

- **Event:** what wakes Homie. A person, timer, sensor or service. It carries whose authority it acts with.
- **Job:** the saved work, owned by one person or the home. The engine works on it in short bursts.
- **Ability:** anything the engine can do. It states whose information it uses, who receives it, whether it changes something and whether that can be undone.
- **Grant:** a person's yes, with a receiver, limits and an end. An action approval is the smallest one.
- **Patch or phone:** where to answer, chosen when the answer is ready.

```mermaid
flowchart LR
  E[Event] -->|starts or wakes| J[Saved job]
  J -->|what its owner may see| L[Engine]
  L -->|asks for an ability| G{Gate}
  G -->|allowed| R[Runner]
  G -->|needs a yes| P[Phone]
  P -->|yes| G
  P -->|no or no answer| L
  G -->|refused| L
  R -->|result| L
  L -->|finished| D[Delivery]
```

**In words:** an event wakes a saved job, the engine asks for abilities, and the gate allows, refuses or asks a person each time. Delivery sends the answer.

- The engine sits behind a port, in an adapter. ADK is the first one. MCP connections belong to the runner's side, never to the engine.
- At a shared patch the job belongs to the home. A personal request is claimed on that person's phone.
- Homie keeps jobs, recent talk and lasting facts apart, and filters them before the engine sees any. A [study of shared agents](https://arxiv.org/abs/2607.05318) found that models don't reliably keep one person's information from another.
- One agent with many skills. Its settings are one versioned profile, so other shapes can be compared later.
- The AI may suggest a grant. Only a person gives one.
- More independence later means wider grants, not new code paths.

The strongest objection is that a framework running the loop is harder to reason about than our own. The answer is that it can act only through the gate, and forgets everything between bursts. The remaining risk is a framework update that adds another way to act, so its version is pinned and a test lists every ability it can reach.

### What was tried

On 26 December 2026, with ADK 2.17.1, a pretend model and pretend abilities on one Mac: several calls ran in one turn, a refused ability never ran, an invented one never ran, a model that never finished was stopped after six rounds, and a step paused for a yes and then continued. Separately, `gemini-4-hydrogen` answered one test message through Vertex AI. Not tried: ADK with real Gemini, a real MCP server, or a restart during a pause.

## Evidence required before acceptance

- The examples in [spec 005](../../specs/005-engine-thin-slice/spec.md), with two homes mixed together, including a restart at every step.
- A test that the engine can reach nothing but guarded abilities, and writes nothing to disk.
- A second engine, even a very small one, passing the same tests.
- An independent review.

## Exit and reconsideration

Turn the engine off in settings. Known phrases, lists and saved jobs stay. Replace the adapter to change framework. Reopen if ADK can't be kept from acting by itself, or if its size or speed becomes a problem.
