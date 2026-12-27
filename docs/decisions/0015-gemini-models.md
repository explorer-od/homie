# 0015 · Gemini 4 Hydrogen through Vertex AI, with Gemini voices

**State:** proposed · **Scope:** harness/adapters, harness/delivery, the cloud deployment · **Decision owner:** project owner

*On 26 December 2026 the owner chose Gemini, and Gemini 4 Hydrogen for this use. The voice model, the route and the settings below are a proposal.*

## Collision check

Keys: model.provider, speech.provider. No earlier record. The [tech stack](../TECH-STACK.md) suggested Sarvam to start, which this replaces. It fits [0014](0014-gcp-first.md), Google Cloud first, and keeps its rule that the harness never calls a Google service directly: the models sit behind ports, with an adapter. [Format files](../../contracts/SPEC.md) and the permission gate are unchanged.

## Need

Understand and answer Marathi, Hindi and English in real rooms. Known phrases need no model.

## Options

| Option | Hard constraints | Evidence and source | Maintenance and cost | Exit cost |
|---|---|---|---|---|
| **Gemini 4 Hydrogen, with a Gemini voice** | Meets them, if the speech test passes. No processing in India | Takes audio and returns text, so a second model speaks. [Model guide](https://ahmetbalaman.com/en/blog/what-is-gemini-4-hydrogen-en/), third party | One provider and one bill. Paid for each request | Low. Another adapter |
| Sarvam for all three steps | An Indian provider | Not tried | A second account and bill | Low |
| Models we run ourselves | Keeps data on our machine | Not tried | A much larger server | Medium |

## Proposal

| Step | Model |
|---|---|
| Speech to text | `gemini-4-hydrogen`, given the audio |
| Choosing what to do | `gemini-4-hydrogen`, at low thinking |
| Text to speech | `gemini-3.8-flash-lite-tts` |

- Three separate steps, not one voice-to-voice model. Known phrases are handled by the harness, and the gate checks every action.
- Reached through Vertex AI with the server's own cloud identity, so no model key is stored.
- Paid use only.
- Model names and thinking level are settings, never written into the core.

The strongest objection is that the family's speech leaves India: Hydrogen is offered on the [global, US and EU endpoints only](https://somaai.earth/ai-footprint/guides/gemini-api-vs-vertex-ai) (third-party reading), and the global one promises no place. The server and its data stay in Mumbai. The second is that thinking takes time and is billed as output, so it starts low.

## Evidence required before acceptance

- The [speech test](../../tests/speech/SPEC.md) with recordings from the family's rooms, in all three languages, against Sarvam.
- The time from the end of speaking to the first sound of the reply.
- The model picks the right allowed action on a fixed set of requests.
- A confirmed monthly cost from real use.
- A check in the Google Cloud console that the model names and endpoints above work for this account.

## Exit and reconsideration

Change the setting or the adapter. No stored data depends on the provider. Reopen if the speech test fails, replies are too slow, the cost passes what the owner accepts, or processing in India becomes a need.
