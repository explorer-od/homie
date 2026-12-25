# Stack comparison

**Direction agreed on 25 December 2026. Nothing here is built.** The [register](decisions/README.md) lists what each decision still needs. The [stack in How we work](HOW-WE-WORK.md#technical-stack) lists the current defaults. This page explains the choices, the alternatives and what was tried in small throwaway samples.

## The answer

**Python for the server, in one Docker container, cloud first.** SQLite for storage, a web app for phones, and MCP for extensions. The first version needs only Python and some TypeScript. C comes later, for people who build hardware.

| Part | Choice | Left out for now | How sure |
|---|---|---|---|
| Server | Python with strict type checks. [0011](decisions/0011-python-core.md) | Go, Rust, an agent framework in the core | Tried |
| Where it runs | One Docker container, cloud first. [0010](decisions/0010-container-first.md) | Several servers, Kubernetes | Judgement |
| Storage | SQLite, encrypted with SQLCipher. [0005](decisions/0005-local-ledger.md), [0007](decisions/0007-encrypted-files.md) | PostgreSQL | Tried |
| Phone app | TypeScript, Preact and Vite. [0009](decisions/0009-phone-app.md) | An installed app, until private notes need it | Read |
| First patch | A web page on an old phone, using the app's code | Soldering | Judgement |
| Real patches, later | C with ESP-IDF v6, one source for all four | Arduino, ESPHome | Read |
| Extensions | Steps, a written guide, or an MCP server. [0012](decisions/0012-simple-extensions.md) | A closed box with its own toolkit | MCP read. Box tried |
| Text on patch screens | Drawn by the server with HarfBuzz. [0008](decisions/0008-drawn-text.md) | A text engine on each patch | Tried |
| Speech and AI | Sarvam to start, easy to swap | Running models yourself | Your speech test decides |
| Formats | Written once as Python types. The rest is generated | Keeping copies in step by hand | Judgement |
| Licence | Apache-2.0. [0013](decisions/0013-licence.md) | AGPL, MIT | Agreed. Needs a licence check |

## What the stack has to do

1. **Last for years** and stay replaceable, part by part.
2. **Have the tools Homie needs**, above all for speech, AI models and Indian languages.
3. **Be easy to join.** Most contributors should never touch the core.
4. **Keep homes and people apart**, and lose nothing when the power goes.
5. **Run anywhere**, cloud first, from the same Docker image.
6. **Cope with weak internet.** Patches keep the clock, running timers and last list. Voice waits.

## Why Python for the server

Agents make writing code cheap in every language. So the choice rests on what agents can't supply: available tools, people who can join in, and an owner who can judge the code.

| | Python | Go | TypeScript | Rust |
|---|---|---|---|---|
| Speech, Indian languages, model testing | **Strongest** | Mostly through online services | Some | Some |
| Agent tools such as Google ADK | Widest choice | Good, and growing | Good | Early |
| Official MCP library | Top tier | Top tier | Top tier | Top tier |
| Owner can review it today | **Yes** | After learning it | No | No |
| Mistakes caught before running | Good, if strict checks are required | Good | Good | **Best** |
| Upkeep over the years | Regular updates | **Least** | Most | Some |
| Languages a contributor meets | Fewest | One more, for speech | Two | One more |

The table is judgement, except where the trials below back it.

**What we give up:** Go needs less upkeep and catches more by itself. Strict type checks, fixed versions, few packages and tests narrow that gap.

**What protects the long term** is not the language. It's the shared formats and the journey tests. With those, any single part can be rewritten in Go or Rust later without changing the rest.

**Proposed [agent loop](AGENT-LOOP.md).** Homie schedules the work. Known phrases use local rules.
A model or an optional ADK adapter can propose steps within six planning rounds. The gate reviews each
action. The phone authenticates people and grants access. Paired patches retain explicitly shared abilities
while personal work stays scoped to its own run. See [decision 0016](decisions/0016-agent-loop.md).

## Extensions

| Way to add something | You need | How it's contained |
|---|---|---|
| Steps | Fill in a file | It only joins abilities you already allow |
| Written guide | Plain writing | The same |
| MCP server | Existing remote endpoint or isolated local server | Select tools explicitly. Every tool asks first. Sign in on the phone |

Built-in uses such as lists, chores and timers are ordinary Python folders in the repo. A closed box for small programs worked in a trial. It was left out because contributors would have to learn something that exists only here.

## Open source and contributions

- **One command starts everything** in pretend mode, with no keys, server or patch.
- **One command checks your work** and says how to fix what's wrong.
- **Three shelves:** official, community and experimental, as in [governance](../GOVERNANCE.md). Community extensions stay in their authors' own repos.
- **Open the repo once "shampoo is over" works** from phone to list, so newcomers can try something real.

| Contribution | You need | Review |
|---|---|---|
| Wording or translation | A browser | One person who reads that language |
| Recipe or routine | A text editor | Checks, and one reviewer |
| Extension | Any language | Shared tests, and a look at what it can reach |
| Built-in use | Python | Checks, and one reviewer |
| App screen | TypeScript | Checks, and one reviewer |
| Sensor or board | C and the board | Checks, and a reading from the real thing |
| Permissions, storage or sign-in | Python | Every check, and the owner |

## Cloud first, in Docker

One image, one running copy, one data folder. [Proposal 0010](decisions/0010-container-first.md) has the details.

**"It doesn't matter where it runs" is true with four conditions:** always on, a disk attached to that machine, one copy at a time, and a secure web address. A small rented server, a home computer or a storage box all fit. Services that sleep between requests don't.

**What gets easier:** no computer at home, one command to start, the family needs no extra network app, and SQLCipher becomes the better storage choice.

**What gets harder:** no voice when the internet is down, sound leaves the home, the front door faces the whole internet, and private reminders and notes have to wait for the wrapped phone app.

## Why not build on Home Assistant?

It's the obvious question, since it already does voice, patches and add-ons.

- Its strength is switching lights and appliances. Homie never operates equipment.
- Its ready-made voice firmware needs Home Assistant itself on the other end.
- Homie's hard part is different: private things for each person, a yes before anything is sent, undo, and several homes on one server.

So Homie should **connect to it, not sit on it**. If you use Home Assistant later, it can be an item that Homie reads from. It's also the best project to learn from.

## Layer by layer

### Server

- **Python**, a currently supported version, with fixed package versions.
- A small web library, Pydantic for checking messages, with types made from the shared schema files, and the official MCP library.
- One container on one small server with its own disk, in an Indian region.
- At most fifteen direct packages, each with a reason and behind one port.

### Storage

- **One SQLite file for each home and each person, each with its own key.** Erasing a person can then mean destroying one key and one file.
- SQLCipher hides the contents and notices if a file was altered.
- The main key is passed in as a secret, not kept beside the files.
- Encryption protects a stolen disk or backup. It can't hide data from whoever controls a running server.
- Copies go to a second place every day. A server's disk is not a backup.

### Phone app

- **TypeScript, Preact and Vite**, a small library that many web developers find familiar.
- It starts as a page you add to the home screen. On iPhone, notifications only work once it's been added there.
- **Notifications say "Something needs your yes", never the words themselves**, because they pass through Apple or Google.
- When the harness is in the cloud, private things must stay on the phone. A web page's storage can be cleared, so private reminders and notes wait for the Capacitor version, which can use the phone's own secure storage.

### Reaching the harness from the phone

- **A domain name you own**, with a free security certificate that renews itself. Family phones need nothing extra.
- It's open to the whole internet, so limits on repeated tries and quick updates matter from the first day.
- Someone who runs Homie at home can use Tailscale instead and keep it hidden.

### Patches

- **C on ESP-IDF v6**, pinned to one version. Espressif's own sound library removes echo and steady noise. It has to be compared with the untouched recording in the speech test, because cleaning can also remove speech.
- Update files are signed, and a bad update goes back by itself.
- Permanent locks in the chip come last. They can't be undone, and a mistake ruins the board.
- The bathroom's small light panel is too low for Marathi words, so it shows symbols and numbers.

### Speech, voice and the AI model

| | On the internet | Run it yourself |
|---|---|---|
| Speech to text | Sarvam Saaras v4 | Indic-Transcribe, about 1.2 GB. Then IndicConformer |
| Voice | Sarvam Bulbul v4 Flash | Hindi has small, quick ones. For Marathi, Indic Parler-TTS is the first to try, and it's heavy |
| AI model | sarvam-105b, or any other with the common chat format | Gemma 4 12B is the first to try, on a machine with 16 GB of memory |

- Hold-to-talk makes this easier. There's a clear start and end, so a model that can't listen live is still usable. If you choose a wake phrase in the [hands-free question](HOW-WE-WORK.md#open-product-conflict-hands-free-capture), the patch also has to spot that phrase by itself, and I haven't checked that for Marathi. Indic-Transcribe takes up to 30 seconds at a time.
- Someone who converted Indic-Transcribe for ordinary processors reports about 2 seconds for an 11-second clip. That's one small test on a machine they don't fully describe.
- Its licence allows commercial use but asks for a credit line.
- Small local AI models are still unreliable at picking the right ability. That's another reason known phrases come first.

### Tests and checks

| Job | Tool |
|---|---|
| Tests and random input | pytest and Hypothesis |
| Strict types and tidy code | Pyright and Ruff |
| Lines and branches covered | coverage.py |
| Planted bugs | mutmut for Python, Stryker for TypeScript |
| Phone app | Vitest, and Playwright at phone sizes with accessibility checks |
| Patches | Espressif's test tools on a normal computer, then real boards |
| Folder boundaries | Our own small check, reading `tools/boundaries.json` |
| Keys, known holes, licences | gitleaks and OSV-Scanner |
| Running it all | GitHub Actions, through the one `./check` command |

## What I tried

Small throwaway samples on a cloud Linux machine. None of the code is kept, and none ran in Docker.

| Question | Result | What it doesn't show |
|---|---|---|
| Does encrypted storage survive a sudden stop? | Python with SQLCipher was stopped 200 times in the middle of saving. Nothing was damaged, half-saved or lost | A real power cut, or a retry after a lost reply. 0005 lists what's still needed |
| Are the files really protected? | A marker word couldn't be found in them. A wrong key was refused. One altered bit was noticed | An expert review of our use of it |
| Can Python handle many patches at once? | 200 pretend patches sent small pieces of sound together. 95% of replies took under 3 thousandths of a second. It used about 74 MB of memory | Real speech, a real network or a small rented server |
| Are mistakes caught before running? | Strict checking found both typing mistakes I planted | Mistakes in meaning |
| Does 100% covered mean good tests? | **No.** A sample had every line and branch covered, but its tests missed 3 of 15 planted bugs | How long it takes on a large folder |
| Is Marathi drawn properly? | HarfBuzz, the engine browsers use, works from Python. A second engine gave the same letters for 30 phrases | How they look on your real screens |
| Would a closed box work, if it's needed later? | Yes. Samples in Go and TypeScript couldn't reach files, websites or keys | A determined attacker, or its memory limit |

## What it costs

All the software above is free to use. You'd pay for a small always-on server, a domain name, Sarvam (about ₹500 a month at 60 requests a day, my estimate) and a GitHub plan while the repo is private. I haven't compared server prices yet.

**Running speech or AI models yourself needs a much larger server.** Start with online services and keep both swappable.

## What could change my mind

| If this happens | Then |
|---|---|
| The speech test fails with every service | Buttons and the phone do more, whatever the stack |
| Strict checks keep missing mistakes in the gate or storage | Rewrite that part in Go or Rust, behind the same tests |
| People want one-tap installs of small programs | Bring back the closed box |
| Internet outages bother the family | Run the same container at home |
| More than about a hundred homes on one server | Look at PostgreSQL |

## Still open

1. **Speech.** Only your recordings can settle it.
2. **A Marathi voice you can run yourself.** Listen to a few before choosing.
3. **Planting bugs in C.** I haven't found and tried a tool. Settle it before the patch's connection code is written.
4. **Where to rent the server.** It has to be always on, with its own disk.
5. **Hands-free or hold-to-talk.** Hold-to-talk stays the starting point because the folder rules already require it. Hands-free is still an open question in How we work.

## Sources

[MCP library tiers](https://modelcontextprotocol.io/docs/sdk.md) · [Google ADK for Go](https://github.com/google/adk-go) · [Google ADK confirmations](https://adk.dev/tools-custom/confirmation/) · [SQLCipher](https://github.com/sqlcipher/sqlcipher) · [SQLite and network disks](https://sqlite.org/wal.html) · [ESP-IDF support](https://dl.espressif.com/public/Espressif-EW26-ESP-IDF-Flyer.pdf) · [ESPHome voice](https://esphome.io/components/voice_assistant/) · [Hindi in LVGL](https://forum.lvgl.io/t/how-to-display-text-in-hindi-using-lvgl/14623) · [Web apps on iPhone](https://www.magicbell.com/blog/pwa-ios-limitations-safari-support-complete-guide) · [Indic-Transcribe](https://indicstack.ai/models/bodhan-ai/indic-transcribe-core) · [Its speed on ordinary processors](https://huggingface.co/omkar9896/indic-transcribe-openvino-int8) · [Speech models for Indian languages](https://blog.gramosoft.tech/best-speech-models-indian-languages/) · [A tool-use test of small models](https://dev.to/vystartasv/google-said-it-had-native-function-calling-i-tested-it-54i7)
