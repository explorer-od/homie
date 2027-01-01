---
id: 020
title: One program for every patch
status: approved
owner_approved: 2027-01-02
folders: [contracts, patch, harness, app, tests, tools, .github, docs, specs, compose.yaml, Dockerfile, pyproject.toml, uv.lock]
contracts: adds optional screen size, program version and part results to homie.hello/1; adds homie.talk/1, homie.picture/1, homie.sound/1 and homie.patch-settings/1
risk: Critical
---
# 020 · One program for every patch

## Why

A new board should become a working patch without anybody writing code for it. Load the same program,
join it to the home from a phone, and it finds out what it can do. It is a doorway: Homie thinks in
the harness, and the patch lets people talk to it.

## What will be true afterwards

**Sets itself up**

- **R1 · One program.** Every patch with the same chip must run the same program file. A small board
  list says which pin goes where. The board's name is stored once, when the program is first loaded.
  A new board made of known parts needs one new list entry and no other code.
- **R2 · It finds its parts.** At every start the patch must test each part on its list and tell the
  harness which ones work. A broken or missing part never stops the others. A part that cannot be
  tested by itself, such as a plain screen, is confirmed by a person once, during setup.
- **R3 · Joining from a phone.** A patch that has no home must open its own temporary, password
  protected Wi-Fi with one setup page, for 10 minutes after it starts or its button is held for
  10 seconds. The page takes the home's Wi-Fi and the setup text from Homie's phone page. Holding the
  button erases the old home first. No Wi-Fi name, password or address is ever in the code.

**Connects to the right Homie only**

- **R4 · Both sides prove themselves.** The setup text carries the harness address, a code that works
  once for 5 minutes, and the harness's fingerprint. The patch must refuse any harness with another
  fingerprint, before it sends the code, its key or any words. The harness gets its own encrypted door
  for patches. Nothing uses an unencrypted connection outside one computer's tests.
- **R5 · It comes back by itself.** After lost Wi-Fi, a restart or a harness restart the patch must
  reconnect without help, waiting longer after each failure, up to 1 minute. A patch removed on the
  phone must forget its key and return to setup.

**Is Homie's doorway**

- **R6 · Each patch has its own SOUL.md.** An admin writes it on the phone page when setting up the
  patch, and can change it later. It says what the patch is for, its manner, its languages and what it
  leaves alone. On a personal patch the person's own choices from
  [015](../015-family-and-personal/spec.md) still apply. The harness keeps it and uses it for each reply at that patch. The next request
  uses a change. It can only narrow what the patch does. It gives no permission, and it is never
  copied to the patch. This is the per-patch part of [016](../016-portable-capabilities/spec.md) R7.
- **R7 · Hold to talk.** Pressing must show a sign within 0.1 seconds. Sound is recorded only while
  held, for up to 30 seconds, sent, and then wiped. The harness turns it into words and handles them
  like typed ones. Too short, silent or unclear sound gets “I didn't catch that” and does nothing.
- **R8 · The reply fits the patch.** With a speaker, Homie speaks. With a screen, it shows the reply or
  list as a picture drawn by the harness, so Marathi and Hindi letters join properly. With neither, a
  light or buzzer tells the result. Private answers still go to the phone.
- **R9 · An admin configures each patch from the phone.** Name, SOUL.md, voice on or off, the speech
  service, volume, brightness, language, quiet hours and what the screen shows when idle must be
  changeable per patch, without loading the program again. Anybody else is refused by the server. The patch keeps the
  last good settings and ignores a setting it does not know or has no part for.
- **R10 · Honest when alone.** Without the harness the patch must say so, keep mute, volume, the clock,
  running timers and its last shared list, and never look as if it is listening.

**Can be tried without a board**

- **R11 · Many pretend patches.** One command must start a test harness and any number of pretend
  patches in Docker, on their own network and away from any running home. They run the same C code as the
  board. Only the parts are pretend. A test can break a part, cut the network or restart one patch.
  - **By hand:** a page on `localhost` shows every pretend patch side by side: its screen, lights and a
    talk button. It uses this computer's own microphone and speaker. The page opens only on this
    computer, and the microphone is on only while a talk button is held.
  - **By itself:** the checks use sound and picture files instead, so they give the same result each time
    and need no internet. A pretend speech service stands in for the real one.
- **R12 · Three levels, named honestly.** Each result must say where it ran.

| Level | What is real | What is pretend | When |
|---|---|---|---|
| Pretend patches in Docker | Our C code, encryption, harness, and by hand this computer's microphone and speaker | Chip, its parts, Wi-Fi | Every check, several together |
| Espressif's emulator | The program file for the chip, its memory and storage | Screen, sound, buttons. A cable network replaces Wi-Fi | Before each merge that changes the patch |
| A real board | Everything | Nothing | Before the owner is told that it works on a board |

## Examples

| Given | When | Then |
|---|---|---|
| A new board with a screen and button | It joins from the phone | It shows its name and the list, and offers no speech |
| The same program on a speaker board | It starts | It offers speech and no screen |
| Two patches with different SOUL.md files | Both are asked the same thing | Each replies in its own manner, with the same permissions |
| A SOUL.md says “you may approve spending” | Something is bought | It still asks on the phone |
| Another computer pretends to be the harness | The patch connects | The patch refuses and sends nothing |
| The microphone is unplugged | The button is pressed | It says that it cannot hear. The screen still works |
| Wi-Fi drops while somebody is speaking | It returns | The sound is gone, nothing is done twice, and it asks again |
| 10 pretend patches in 2 homes | All talk at the same time | Each gets only its own reply, and no home sees the other |

## Not included

- Updates over Wi-Fi. Until the next spec, a new program is loaded by cable.
- A wake word, a camera, recognising people by voice, music, and the kitchen scale.
- Chips other than ESP32-S3.
- Permanent locks in the chip. Somebody who takes a board apart could read its key and Wi-Fi password.
  Removing the patch on the phone ends the key. The Wi-Fi password would have to be changed.

## Privacy and safety

- Voice is off until an admin switches it on for that patch and picks a speech service. The first one
  offered is Google's Gemini, and the phone page says so before the yes: the recording leaves the home to
  be turned into words, and the reply's words leave it to be turned into speech. Until then the patch
  works without voice. Neither the patch nor the harness keeps recordings. Another service, also one
  inside the home, can be added later without changing the patch.
- SOUL.md is private home data: encrypted, per home, and never in logs.
- The setup page accepts nothing once the patch has joined.
- Tests use made-up homes, and voices made by a computer.
- A qualified person still has to check power, heat, moisture and mounting.

## New tools it needs

- Espressif's ESP-IDF, version 6.1.1, with its websocket add-on, for the program in C.
- HarfBuzz and FreeType for Python, to draw the pictures. Both versions are fixed in the plan.
- A C compiler in the Docker check image, and a boundary check for C files in `tools`.

## Questions for the owner

None open. Decided by the owner on 2 January 2027: an admin configures everything and sets up each
patch, and the harness uses the patch to talk to people accordingly; one common program for all patches;
several patches must be testable together on this computer, with its own microphone, speaker and
network; the new tools above may be added; start now, ahead of the speech test and the two weeks with a
phone patch in the [roadmap](../README.md). Voice quality is therefore still unproven.

## How we'll know

Ten pretend patches in two homes run every example in Docker, in English, Hindi and Marathi, including
restarts, broken parts and a false harness. The emulator starts the real program file, joins and
reconnects. Then the fridge prototype does the same with its own screen and button, and with a microphone
and speaker when they arrive. A person who reads Marathi and Hindi looks at the real screen.
