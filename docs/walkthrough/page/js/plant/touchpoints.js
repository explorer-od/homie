// What each way in or out is made of, and what the patch's own program would do, step by step.
// exists: what is in the repo; plan: what is only designed.
const patch = (name, parts, extra) => ({
  name,
  kind: "device",
  state: "plan",
  now: "Only designed. A stand-in program, tests/standins/patch.py, speaks for it today.",
  hard: extra.hard,
  soft: "One firmware for all four patches, in C for the ESP32-S3: boards, parts, link, setup, shell. Only the board file differs.",
  parts,
  sends: "homie.pair/1 once, then homie.hello/1 (which parts work) and homie.request/1 (the words)",
  gets: `homie.answer/1, fitted to its parts: ${extra.gets}`,
  off: "Says that homie can't be reached. Keeps the clock, volume, mute, running timers and the last list.",
  papers: [extra.paper, "patch/SPEC.md"],
  open: true,
});
export const POINTS = {
  bathroom: patch("Bathroom patch", ["mic", "speaker", "light"], {
    hard: "A speaker with a light for the bathroom. Its cord, power and moisture stay “not checked” until a qualified person signs.",
    gets: "spoken words and a light",
    paper: "hardware/bathroom/SPEC.md",
  }),
  kitchen: patch("Kitchen patch", ["mic", "speaker", "screen", "light", "button"], {
    hard: "A scale stand. The scale isn't in the stand-in yet, and no message for a weight exists.",
    gets: "spoken words, text on the screen and a light",
    paper: "hardware/kitchen/SPEC.md",
  }),
  fridge: patch("Fridge patch", ["mic", "screen", "light", "button"], {
    hard: "A list on the fridge door, on a battery. Its magnets stay “not checked” until a pull test is signed.",
    gets: "text on the screen and a light, no speech",
    paper: "hardware/fridge/SPEC.md",
  }),
  nightstand: patch("Nightstand patch", ["mic", "speaker", "screen", "light", "buzzer"], {
    hard: "A dock that charges a phone. How warm it gets must be measured.",
    gets: "spoken words, text on the screen, a light and a buzzer",
    paper: "hardware/nightstand/SPEC.md",
  }),
  phone: {
    name: "Approving phone",
    kind: "people",
    state: "part",
    now: "homie's half works: an approving phone can pair, sees what waits and answers. The app itself is only designed.",
    hard: "Any phone.",
    soft: "By the plan a phone page with five screens: Today, Ask, Inbox, Abilities, Home. Its folder app/ holds papers and no program.",
    parts: ["screen"],
    sends: "homie.approval/1 with yes or no",
    gets: "homie.approval/1: what would leave the home, who gets it, and until when it waits. One hour",
    off: "By the plan it shows the last known state, and never keeps a yes for later.",
    papers: ["app/SPEC.md"],
    gap: "phone-page",
  },
  computer: {
    name: "homie's computer",
    kind: "station",
    state: "ok",
    now: "Works today, in Docker.",
    hard: "Any computer that runs Docker. It holds the main key and one locked file for each home.",
    soft: "The homie server: Python, all of layer 3.",
    parts: [],
    sends: "Pairing codes, on its own screen",
    gets: "The owner's commands: --setup, --issue-code, --approver-code, --home, --install, --switch-on, --make-trial",
    off: "Patches get no answer. When it stops, it finishes what it has begun and takes nothing new.",
    papers: ["harness/SPEC.md"],
    gap: "remove-command",
  },
  web: {
    name: "Web door",
    kind: "port",
    state: "ok",
    now: "Works today. The line isn't encrypted yet.",
    hard: "A network port of homie's computer.",
    soft: "http_server.py with the aiohttp library. Three addresses: /pair, /ws, /health.",
    parts: [],
    sends: "Answers, and questions for the approving phone",
    gets: "Messages of up to 16 KB, each with the patch's own key",
    off: "The patch's line breaks. Answers of longer jobs are kept until the patch connects again.",
    papers: ["harness/adapters/web/http_server.py"],
    gap: "no-tls",
  },
  tools: {
    name: "Tool servers",
    kind: "outside",
    state: "part",
    now: "homie can call a tool server that speaks MCP. Each tool must be described by hand in a skill file.",
    hard: "Somebody else's computer.",
    soft: "Any MCP server. In the repo: a pretend shop, tests/standins/shop.py.",
    parts: [],
    sends: "Text",
    gets: "One piece of text for one tool, after a yes",
    off: "homie waits ten seconds, then says: “I'm not sure that happened.”",
    papers: ["harness/adapters/mcp_client/client.py"],
    gap: "one-argument",
  },
};
export const ORDER2 = Object.keys(POINTS);
// The eight things the patch's program does with one request. Every sketch is ours: it is not in the repo and was never compiled.
const S = (id, icon, module, title, got, did, gives, rule, o) => ({
  id,
  icon,
  module,
  title,
  got,
  did,
  gives,
  rule,
  ...o,
});
export const FLOW = [
  S(
    "press",
    "button",
    "shell",
    "You hold the talk control. The light shows it at once.",
    ["your hand", [["talk control", "held"]]],
    ["Shows a sign within a tenth of a second", "Opens the microphone only now"],
    ["“listen”", [["microphone", "open"]]],
    ["SHL-1", "Every press gives a sign within a tenth of a second.", "patch/shell/SPEC.md"],
    {
      wrong: [
        ["homie can't be reached", "The patch", "It says so at once", "Nothing is sent"],
        ["The light says “listening” and it isn't", "Rule SHL-3 forbids it", "Tested in every state", "Nothing"],
      ],
      tries: "None: a press is a press. No paper says how a shaky contact is smoothed.",
      code: `// shell.c
void on_talk(bool held) {
  light_show(held ? LIGHT_HEARING : LIGHT_OFF);  // SHL-1: at once
  if (held) mic_open();                          // PAT-2: only while held
  else      mic_close();
}`,
    },
  ),
  S(
    "record",
    "mic",
    "parts",
    "The microphone turns the sound into numbers.",
    ["sound", [["you say", "Shampoo is over"]]],
    ["Reads small pieces of sound", "Stops the moment you let go"],
    ["sound as numbers", [["kept in", "memory only"]]],
    ["PAT-2", "Nothing is recorded unless the talk control is held.", "patch/SPEC.md"],
    {
      wrong: [
        [
          "The microphone is broken",
          "Its own self-test",
          "It's left out of the hello message",
          "homie offers no skill that needs it",
        ],
        ["A reading is impossible", "The driver", "Dropped and counted", "A short gap"],
      ],
      tries: "A driver never makes the others wait (DRV-2). No paper names a time limit.",
      code: `// parts/mic.c
size_t mic_read(int16_t *out, size_t room) {
  size_t got = 0;
  if (!talk_is_held()) return 0;                 // PAT-2
  i2s_channel_read(mic, out, room, &got, pdMS_TO_TICKS(20));
  return got;                                    // DRV-2: never blocks for long
}`,
    },
  ),
  S(
    "pack",
    "pack",
    "shell",
    "The words go into one message with a number of its own.",
    ["sound as numbers", [["from", "microphone"]]],
    ["Gives the message a number", "Says that the control was held", "Turns sound into words: nobody does this yet"],
    [
      "a message",
      [
        ["format", "homie.request/1"],
        ["number", "b-1"],
        ["words", "Shampoo is over"],
      ],
    ],
    [
      "homie.request/1",
      "The contract takes words, up to its limit, and only with “held”.",
      "contracts/schemas/homie.request.1.schema.json",
    ],
    {
      undone: 2,
      wrong: [
        [
          "The contract has no place for sound",
          "Nobody",
          "homie's papers still have to say how sound travels",
          "Today a stand-in types the words",
        ],
      ],
      tries: "Once. The number lets homie know the same message again.",
      code: `// shell.c
void pack(const char *words, char *out, size_t room) {
  char id[16];
  next_number(id, sizeof id);                    // one number for each request
  snprintf(out, room, "{\\"format\\":\\"homie.request/1\\","
    "\\"request_id\\":\\"%s\\",\\"text\\":\\"%s\\","
    "\\"held\\":true,\\"language\\":\\"en\\"}", id, words);   // words must be escaped first
}`,
      gap: "speech",
    },
  ),
  S(
    "send",
    "send",
    "link",
    "The link sends it to the one homie it was paired with.",
    [
      "a message",
      [
        ["number", "b-1"],
        ["words", "Shampoo is over"],
      ],
    ],
    ["Shows its own key", "Speaks only to its own homie"],
    [
      "the message, on the line",
      [
        ["key", "iGpf…"],
        ["to", "homie's web door"],
      ],
    ],
    ["LNK-1", "Only the paired harness is accepted.", "patch/link/SPEC.md"],
    {
      wrong: [
        ["The line is cut", "The link", "It connects again, slower each time (LNK-3)", "“homie isn't there”"],
        ["The key is lost", "The link", "Back to pairing. It never connects without a key", "The pairing light"],
      ],
      tries: "It tries again, and slows down so that it doesn't flood homie (LNK-3). No paper names the seconds yet.",
      code: `// link/link.c
esp_err_t link_send(const char *msg, size_t n) {
  if (!esp_websocket_client_is_connected(ws)) {
    reconnect_later(wait_ms);                    // LNK-3
    wait_ms = MIN(wait_ms * 2, 60000);           // our guess: double, up to a minute
    return ESP_ERR_INVALID_STATE;
  }
  wait_ms = 500;
  return esp_websocket_client_send_text(ws, msg, n, pdMS_TO_TICKS(1000)) < 0
    ? ESP_FAIL : ESP_OK;
}`,
      gap: "patch-link",
      meet: "Here the two halves meet. homie's half is built: its web door takes this very message today, over a line that isn't encrypted. The patch's half is a sketch.",
    },
  ),
  S(
    "wait",
    "wait",
    "shell",
    "The patch waits. homie is working now.",
    ["the message is out", [["number", "b-1"]]],
    ["Shows “thinking”", "Remembers which number it waits for"],
    ["nothing yet", [["waiting for", "b-1"]]],
    [
      "SHL-3",
      "The patch never looks as if it is listening when it isn't, or the other way round.",
      "patch/shell/SPEC.md",
    ],
    {
      wrong: [
        [
          "No answer comes",
          "Nobody: no paper says how long to wait",
          "The same message could be sent again. homie would know it",
          "A light that thinks for ever",
        ],
      ],
      tries: "Not decided. homie is ready for the same number to come twice.",
      code: `// shell.c
void on_sent(const char *id) {
  strlcpy(waiting_for, id, sizeof waiting_for);
  light_show(LIGHT_THINKING);
  // homie's papers don't say how long to wait.
}`,
      gap: "patch-link",
      inside: true,
    },
  ),
  S(
    "receive",
    "message",
    "link",
    "The answer comes back to this patch, because its key asked.",
    [
      "an answer",
      [
        ["number", "b-1"],
        ["says", "Added Shampoo to the list."],
        ["light", "ok"],
      ],
    ],
    ["Is it the number we wait for?", "Checks the message against its contract"],
    [
      "the answer",
      [
        ["says", "Added Shampoo to the list."],
        ["light", "ok"],
      ],
    ],
    [
      "homie.answer/1",
      "One answer for each request, with the parts this patch has.",
      "contracts/schemas/homie.answer.1.schema.json",
    ],
    {
      wrong: [
        [
          "An older answer comes first",
          "The patch, by the number",
          "It's shown too, but isn't taken for this one",
          "The late answer",
        ],
        ["The message can't be read", "The link", "Dropped", "Nothing"],
      ],
      tries: "Nothing to try: homie sends it once.",
      code: `// link/link.c
void on_message(const char *msg, size_t n) {
  answer_t a;
  if (!answer_parse(msg, n, &a)) return;         // homie.answer/1
  if (strcmp(a.request_id, waiting_for) == 0) waiting_for[0] = 0;
  shell_show(&a);
}`,
    },
  ),
  S(
    "show",
    "speaker",
    "parts",
    "The patch speaks the words and lights up.",
    [
      "the answer",
      [
        ["says", "Added Shampoo to the list."],
        ["light", "ok"],
      ],
    ],
    ["Gives each part its share", "Shows Marathi and Hindi only as a picture it was sent"],
    [
      "what you notice",
      [
        ["you hear", "Added Shampoo to the list."],
        ["you see", "a green light"],
      ],
    ],
    ["PAT-4", "A patch never lays out Marathi or Hindi text itself. It shows the picture it is sent.", "patch/SPEC.md"],
    {
      wrong: [
        ["The speaker is broken", "Its self-test, at the next hello", "homie then sends only the light", "A light"],
      ],
      tries: "Once.",
      code: `// shell.c
void shell_show(const answer_t *a) {
  if (a->spoken[0]) speaker_say(a->spoken);      // voice: not decided where it's made
  if (a->shown[0])  screen_show(a->shown);
  light_show(a->signal);                         // ok, ask or error
}`,
      gap: "drawn-text",
    },
  ),
  S(
    "forget",
    "trash",
    "shell",
    "The patch forgets what was said.",
    ["the sound and the words", [["still in", "memory"]]],
    ["Wipes the sound", "Wipes the words"],
    ["nothing", [["kept", "nothing you said"]]],
    ["PAT-3", "A patch keeps nothing said after it has been sent or dropped.", "patch/SPEC.md"],
    {
      wrong: [
        [
          "The power goes before it forgets",
          "Nothing was ever written to the flash memory",
          "It's gone with the power",
          "Nothing",
        ],
      ],
      tries: "Once.",
      code: `// shell.c
void forget(void) {
  mbedtls_platform_zeroize(sound, sizeof sound); // PAT-3
  mbedtls_platform_zeroize(words, sizeof words);
  light_show(LIGHT_OFF);
}`,
    },
  ),
];
