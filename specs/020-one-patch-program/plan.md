# Plan for 020 · One program for every patch

**Spec:** [020](spec.md), approved on 2 January 2027
**Read first:** the SPEC.md of [patch](../../patch/SPEC.md) and its five folders, [front_door](../../harness/front_door/SPEC.md),
[delivery](../../harness/delivery/SPEC.md), [adapters](../../harness/adapters/SPEC.md), [contracts](../../contracts/SPEC.md) and [tools](../../tools/SPEC.md)

## Approach

Everything a patch decides lives in plain C that never touches hardware, sockets, threads or the clock.
It is told what happened (button down, message arrived, connection lost, time passed) and answers with
what to do (connect, send, draw, light, play, save). On a board, a thin layer on ESP-IDF joins it to the
chip. On this computer, a small Python program loads the same C files and joins them to Docker's network,
a page on `localhost`, or test files. So the code under test is the code on the board.

Memory is fixed when the patch starts. The C code never asks for more, so a long run cannot use it up.

**Considered instead:** ESP-IDF's own Linux target, which would also run its networking code here. It is
still called experimental, and its image is a 4.2 GB download for every check. The emulator covers that
code before a merge instead. A second choice was a separate pretend patch in Python, which exists today:
it can pass while the board fails.

## Applicable decisions

All of these are still proposed in the [register](../../docs/decisions/README.md). The owner's approval of spec
020 covers their use here.

- [0008](../../docs/decisions/0008-drawn-text.md): the harness draws the text.
- The firmware choice in [TECH-STACK](../../docs/TECH-STACK.md): C on ESP-IDF 6, pinned to 6.1.1.
- The open conflict about hands-free capture does not arise: this spec keeps hold-to-talk.

## Boundaries and vocabulary

| Effect | Owner | Rule |
|---|---|---|
| Which pin goes where | patch/boards | BRD-1, BRD-2 |
| Testing and driving one part | patch/parts | DRV-1, DRV-2 |
| Identity, pairing, fingerprint, reconnecting | patch/link | LNK-1, LNK-3 |
| Working parts, hello, setup page, settings | patch/setup | SET-1, SET-2 |
| Button, lights, screen states, recording, offline | patch/shell | SHL-1 to SHL-3, PAT-2, PAT-3 |
| The harness's encrypted door and its fingerprint | harness/adapters/web, harness/app | HAR rules |
| SOUL.md and settings of each patch | harness/records, harness/app | GATE-6 |
| Drawing a picture | harness/delivery through a port | DEL-4, PAT-4 |
| Sound to words, and words to sound | a new speech port and its adapter | CON-5 |

LNK-2, signed updates, stays unbuilt and says so. “Soul” and “pretend patch” are added to the vocabulary.

## Files

| File | Create or change | Its one job |
|---|---|---|
| `tools/checks/native.py` | create | Rules for C files: what they include, size, no switched-off checks, lines and branches run |
| `contracts/schemas/homie.{talk,picture,sound,patch_settings}.1.schema.json` | create | The four new messages |
| `contracts/schemas/homie.hello.1.schema.json` | change | Optional screen size, program version, part results |
| `contracts/generated/*.h` | create | Limits and field names for C, made from the format files |
| `patch/boards/boards.{h,c}` | create | One pin table for each board, and the pretend one |
| `patch/parts/*.{h,c}` | create | One driver for each part, over a small table of chip functions |
| `patch/link/{json,link}.{h,c}` | create | Reading and writing messages with fixed memory. The connection's states |
| `patch/setup/{setup,page}.{h,c}` | create | Self-test, hello, setup text, setup page |
| `patch/shell/{shell,patch}.{h,c}` | create | What a person sees and feels. The top of the program |
| `patch/shell/chip/` | create | The ESP-IDF project: start-up, Wi-Fi, encryption, storage |
| `harness/adapters/web/patch_door.py` | create | The encrypted door, its certificate and fingerprint |
| `harness/app/patch_profiles.py` | create | SOUL.md and settings for each patch |
| `harness/ports/{picture,speech}.py` | create | The two new plugs |
| `harness/adapters/{drawing,gemini_speech}/` | create | HarfBuzz (uharfbuzz 0.57.0) with FreeType (freetype-py 2.5.1), both fixed in `pyproject.toml` and `uv.lock`. Gemini |
| `app/screens/patches.js` | create | The admin's page for one patch |
| `tests/standins/pretend/` | create | Pretend patches in Docker and the `localhost` page |
| `compose.yaml` | change | The `patches` profile, on a network of its own |

## Between the parts

- **The C core.** `patch_start(patch*, const char* board_name, const patch_ops*)`: setup looks the name up,
  so shell never imports patch/boards. Then one call for each event:
  `patch_network(up)`, `patch_opened()`, `patch_closed(reason)`, `patch_text(bytes, n)`,
  `patch_binary(bytes, n)`, `patch_button(down)`, `patch_heard(samples, n)`, `patch_tick(now_ms)`.
  `patch_ops` holds the answers: `connect`, `trust`, `send_text`, `send_binary`, `close`, `draw`, `light`,
  `record`, `play`, `save`, `load`, `erase`. One thread calls all of it.
- **Setup text.** `homie1|https://address:port|CODE|fingerprint`. The fingerprint is the SHA-256 of the
  harness's certificate, in 64 hexadecimal characters. A text with anything else is refused whole.
- **Trust.** The encryption layer hands the certificate's SHA-256 to `link_trusts()` during the handshake,
  so nothing has been sent when it refuses.
- **Sound.** `homie.talk/1` starts and ends one recording. Between them go binary messages of at most
  8 KB: 16 kHz, 16 bit, one channel. `homie.sound/1` does the same for the reply. Sound is sent while the
  button is held, so a patch never holds a whole recording.
- **Setup page.** The patch's own Wi-Fi uses WPA2 with a password made for that patch, and lets one phone
  join. The page listens only on that network and only while joining. A board with a screen shows the
  password. One without has it printed when the program is loaded.
- **Pictures.** `homie.picture/1` gives size, kind and byte count, then binary messages with two bytes for each dot.
  A picture that is late, short or of another size is dropped and the last one stays.
- **Settings.** `homie.patch-settings/1` carries a revision. The patch saves it only when all of it is valid.

## Whose words, and whose yes

A patch talking to its own harness needs no yes: both are in the home. Sending sound to a speech service
outside does (rule 5), and the harness settles it before the first byte goes, in both directions.

| At the patch | Whose words they are | What may go to a speech service |
|---|---|---|
| A person's phone has confirmed them, or it is their personal patch | That person's | Only with their own yes, from their phone. The admin's is not enough |
| A shared patch, nobody confirmed | Unknown. They could be somebody's private words | Nothing. The patch says so and offers the phone and its buttons |
| The environment cannot be told | Unknown | Nothing |

Rule 5 lets the admin say yes for the shared home and never for another person's private things. Sound must
leave before anybody can know what is in it, so the admin's yes cannot cover an unconfirmed speaker.

**What the owner wants, and what it waits for.** On 2 January 2027 the owner said that an unconfirmed person at a
shared patch should be heard as the shared home. That needs a change of rule 5, which only the owner makes, in a
change that does nothing else. Until it is merged, the second row stands. The check for it is one function with
one test, so that change is small.

**Asking for something private.** The owner also decided: when somebody who is not confirmed asks for private
things at a shared patch, by voice or otherwise, Homie says that they are not in their own space and must
confirm on their phone first. It says nothing about whether such things exist, and does nothing.

The patch and the phone page always show when voice goes to a service. A yes ends when the service or what is
sent changes, and its giver can stop it. Private answers are never turned into speech: they go to the phone.
Nobody is recognised by voice.

## Memory

| Buffer, largest profile (320 by 240 screen, microphone, speaker) | Bytes | When full or finished |
|---|---|---|
| Sound waiting to be sent | 64,000 (2 seconds) | The recording is dropped, the buffer zeroed and the person told |
| Sound waiting to be played | 64,000 | The sender is held back |
| One picture | 153,600 | A larger one is refused whole |
| One message in, one out | 16,384 and 4,096 | A larger one is refused whole |

Sound buffers are zeroed after sending, on giving up, on a lost connection and at start. Encryption,
Wi-Fi and stacks need more, which is measured and not assumed: this computer proves the limits and
zeroing, the emulator measures free memory of the chip build, and only a real board measures how fast a
press shows. A profile that cannot do 30 seconds is a finding against the spec.

## Timers and the list when alone

The harness keeps the schedules, as since #151. The patch holds a read-only copy: schedule ID, seconds
left and label, and the shared list without anything private. Each copy replaces the last.

- Alone, the patch counts down, announces, and remembers the ID across a restart.
- Back again, a due answer carries the schedule ID as its request ID, so the patch stays quiet for an ID it
  already announced. A timer cancelled while the patch was alone may still ring, and the patch says it is alone.

No format in spec 020 carries this copy. By the owner's decision a small successor spec adds it (T16).

## Order

T01 alone first, because the base's checks refuse every C file until it is merged. Then T18 and T02, then T15
and T17, so the emulator can run from the first patch code. After that two lines can run at the same time: the
harness (T03, T07, T09, T10) and the patch (T04, T05, T08, T06). T11 needs both. T12 needs the patch line
and T03. T13 needs T11 and T12. One writer for each task, at most two at once. Each task is its own pull
request and is tried with the real thing, not only with tests.

## What could go wrong

- **The chip behaves unlike this computer.** The emulator and the fridge prototype exist for that. Only T13
  may say that something works on a board.
- **The certificate needs a library.** Python can't make one. The owner agreed on 2 January 2027 to use
  `cryptography` 51.0.1, which the server image already holds because Google's login library needs it. T19 names
  it, so that it can't disappear or change by itself.
- **Certificate lost or data moved.** The fingerprint changes and every patch refuses the harness. The
  certificate is kept with the data and its key is encrypted with the main key, so a backup carries both.
- **Sound fills the memory.** 30 seconds are 960,000 bytes, so sound is streamed and not kept. See Memory.
- **An older patch or harness.** Every new field is optional, and unknown messages are ignored by the patch.
- **Cost.** Speech uses the same daily limits as the engine. Checks never call Gemini.
- **Going back.** With `HOMIE_PATCH_PORT` unset there is no patch door, and everything works as today.
