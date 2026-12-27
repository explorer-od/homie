// One run, person by person: what each one got, did and passed on. The film, the plan and the tabs all read this list.
const cut = (s, n) => {
    s = String(s ?? "");
    return s.length > n ? `${s.slice(0, n - 1)}…` : s;
  },
  short = (s, n = 8) => `${String(s).slice(0, n)}…`,
  and = (a) => (a.length > 1 ? `${a.slice(0, -1).join(", ")} and ${a.at(-1)}` : (a[0] ?? "nothing"));
const PART = { mic: "microphone", speaker: "speaker", light: "light", screen: "screen", button: "button" },
  HTTP = { 401: "unauthorized", 429: "rate_limited", 503: "unavailable" };
export const NAME = {
  you: "You",
  patch: "The patch",
  shell: "Patch",
  receptionist: "Connection",
  doorkeeper: "Key check",
  checker: "Format check",
  dispatcher: "Line control",
  librarian: "Skill shelf",
  interpreter: "Phrase match",
  officer: "Permission gate",
  undoclerk: "Undo note",
  operator: "Runner",
  keeper: "Records",
  vault: "Store",
  wordsmith: "Reply writer",
  announcer: "Fit to the patch",
};
export const CLASS = {
  shell: "patch/shell, planned",
  receptionist: "http_server.py",
  doorkeeper: "FrontDoor",
  checker: "Request",
  dispatcher: "HomieRuntime",
  librarian: "Registry",
  interpreter: "Planner",
  officer: "Gate",
  undoclerk: "UndoNotes",
  operator: "Runner",
  keeper: "RecordsService",
  vault: "SqlCipherStore",
  wordsmith: "answers.py",
  announcer: "delivery.py",
};
export const PARTS = [
  ["At the door", ["say", "receive", "door", "check"]],
  ["Understanding it", ["dispatch", "shelf", "words"]],
  ["Allowing it", ["gate"]],
  ["Doing it", ["note", "do", "record", "store"]],
  ["Answering", ["sentence", "fit", "send"]],
];
export const ORDER = PARTS.flatMap(([, ids]) => ids);
const F = {
  door: "harness/front_door/door.py",
  web: "harness/adapters/web/http_server.py",
  rt: "harness/app/runtime.py",
  reg: "harness/registry/registry.py",
  plan: "harness/planner/planner.py",
  gate: "harness/gate/gate.py",
  undo: "harness/app/undo_notes.py",
  run: "harness/runner/runner.py",
  rec: "harness/records/service.py",
  store: "harness/adapters/sqlcipher/store.py",
  ans: "harness/app/answers.py",
  del: "harness/delivery/delivery.py",
  req: "contracts/generated/homie_request_1.py",
};
// a card: what it is, up to three short rows, and the whole value. The marked row is the part that's worked on.
const card = (what, rows, full, mark = 0) => ({ what, rows, full, mark });

export function steps(run) {
  const all = (fn) => run.calls.filter((c) => c.fn === fn),
    one = (fn) => all(fn)[0],
    out = [],
    sent = run.result.sent?.at(-1),
    http = run.result.http,
    add = (s) => {
      out.push({ ok: true, state: "built", ...s, cls: CLASS[s.who] });
      return s;
    },
    us = run.us ?? {},
    way = run.way ?? run.id; // what was wrong in this home, if anything
  const door = all("FrontDoor.verify").at(-1),
    read = one("_read_object"),
    raw = read ? JSON.parse(read.args.raw) : { request_id: "b-1", text: "Shampoo is over", language: "en" },
    key = door?.args.token ?? "",
    who = door?.result,
    print = one("FrontDoor._lookup")?.args.candidate ?? "",
    at = who?.label ?? run.input?.at ?? "bathroom";
  const plan = one("Planner.plan"),
    P = plan?.result,
    offer = one("Registry.offered_on"),
    gate = one("Gate.decide"),
    G = gate?.result,
    note = one("UndoNotes.note"),
    did = one("Runner.run"),
    R = did?.result,
    save = one("RecordsService.add"),
    undone = did && one("RecordsService.undo"),
    listed = !undone && did && one("RecordsService.read"),
    kept = one("FakeStore.append_entry"),
    phrase = one("phrase_answer"),
    fit = one("deliver"),
    crash = one("_error"),
    words = raw.text ?? "",
    answer = sent;
  const turned = http >= 400,
    msg = (r = raw) => [
      ["words", cut(r.text || "(empty)", 22)],
      ["number", r.request_id],
      ["language", r.language ?? "(missing)"],
    ];

  add({
    id: "say",
    who: "shell",
    state: "planned",
    title: "You hold the patch and say it.",
    got: card(
      "your voice",
      [
        ["you say", cut(words || "Shampoo is over", 24)],
        ["at", `the ${at} patch`],
      ],
      { say: words || "Shampoo is over", at },
    ),
    did: [
      ["The patch records while you hold it", null],
      ["The sound becomes words", null],
      ["The words go out with the patch's own key", null],
    ],
    op: { k: "turn", a: "sound", tool: "speech to text", b: cut(words || "Shampoo is over", 18) },
    gives: card("a message", [["key", key || "9hT2…"], ...msg().slice(0, 2)], {
      authorization: `Bearer ${key}`,
      message: raw,
    }),
    note: "The patch, and the part that turns sound into words, are only designed. In this run a stand-in patch types the words.",
    code: ["patch/shell/SPEC.md", "SHL-1", 3],
  });
  add({
    id: "receive",
    who: "receptionist",
    title: "The connection opens the line and asks who is calling.",
    got: card("a message", [["key", key], ...msg().slice(0, 2)], { authorization: `Bearer ${key}`, message: raw }),
    did: [
      ["Takes the key off the message", true],
      ["Lets nothing in before the key is checked", true],
    ],
    op: { k: "lift", a: `key ${key}`, b: "to the key check" },
    gives: card(
      "the key",
      [
        ["key", key],
        ["comes from", door?.args.source ?? ""],
      ],
      { token: key, source: door?.args.source },
    ),
    code: [F.web, "async def _handle_ws(", 12],
  });
  if (door) {
    const r = door.raised,
      why = r?.type === "RateLimitedError" ? "429" : r?.type === "FrontDoorUnavailableError" ? "503" : "401";
    add({
      id: "door",
      who: "doorkeeper",
      us: us.doorkeeper,
      ok: !r,
      title: !r
        ? "The key check finds out which patch is calling."
        : why === "429"
          ? "The key check makes this place wait."
          : why === "503"
            ? "The key check can't look the key up."
            : "The key check doesn't know this key.",
      got: card(
        "the key",
        [
          ["key", key],
          ["comes from", door.args.source],
        ],
        door.args,
      ),
      did:
        why === "429"
          ? [
              ["Makes a print of the key", true],
              ["No such print", false],
              ["Fourth wrong key: wait 60 seconds", false],
            ]
          : why === "503"
            ? [
                ["Makes a print of the key", true],
                ["Reads the list of keys", false],
              ]
            : [
                ["Makes a print of the key", true],
                ["Looks for the same print in its list", !r],
                ...(r ? [] : [["Finds the home and the patch", true]]),
              ],
      op: {
        k: "compare",
        from: `key ${key}`,
        a: `print ${short(print, 6)}`,
        tool: "SHA-256",
        b: r ? (why === "503" ? "list can't be read" : "no such print") : `${at} ${short(print, 6)}`,
        ok: !r,
      },
      gives: r
        ? card(
            "a refusal",
            [
              ["status", why],
              ["says", HTTP[why]],
            ],
            { status: +why, error: HTTP[why] },
          )
        : card(
            "who is calling",
            [
              ["home", who.home_id],
              ["patch", who.label],
              ["it has", who.parts.map((p) => PART[p] ?? p).join(", ")],
            ],
            who,
            1,
          ),
      code: r
        ? why === "429"
          ? [F.door, "def _refuse_if_limited(", 4]
          : why === "503"
            ? [F.door, 'raise FrontDoorUnavailableError("harness needs attention")', 1]
            : [F.door, "def _fail_source(", 11]
        : [F.door, "def _lookup(", 26],
    });
  }
  if (!turned && read) {
    const bad = !one("HomieRuntime.handle_request");
    add({
      id: "check",
      who: "checker",
      us: us.checker,
      ok: !bad,
      title: bad
        ? "The format check can't accept this message."
        : "The format check holds the message against its contract.",
      got: card("the text of the message", msg(), { raw: read.args.raw }),
      did: [
        ["It is readable JSON", true],
        ["It has a number, words and a language", !bad],
        ["Nothing in it that doesn't belong", bad ? null : true],
      ],
      op: {
        k: "ticks",
        items: [
          ["number", true],
          [bad ? "no words" : "words", !bad],
          [bad && raw.language === undefined ? "no language" : "language", bad ? raw.language !== undefined : true],
        ],
      },
      gives: bad
        ? card(
            "an answer",
            [
              ["status", answer.status],
              ["shows", cut(answer.shown, 26)],
            ],
            answer,
            1,
          )
        : card("a request", msg(), one("HomieRuntime.handle_request").args.request),
      code: bad ? [F.web, "def _failure_answer(", 12] : [F.web, "req = Request.model_validate(data)", 2],
    });
  }
  const H = one("HomieRuntime.handle_request");
  if (H) {
    const stop = !plan;
    add({
      id: "dispatch",
      who: "dispatcher",
      us: us.dispatcher,
      ok: !stop,
      title: stop
        ? "The line control takes nothing new: homie is shutting down."
        : "The line control hands it from machine to machine.",
      got: card(
        "a request, and who sent it",
        [
          ["words", cut(words, 22)],
          ["home", who.home_id],
          ["patch", who.label],
        ],
        { request: H.args.request, caller: H.args.caller },
      ),
      did: stop
        ? [["Is homie still open?", false]]
        : [
            ["Is homie still open?", true],
            ["Is this phone only for saying yes?", true, "No, it's a patch"],
            ["Catches whatever breaks from here on", true],
          ],
      op: stop
        ? { k: "ticks", items: [["open for work", false]] }
        : {
            k: "ticks",
            items: [
              ["homie is open", true],
              ["it's a patch", true],
            ],
          },
      gives: stop
        ? card(
            "an answer",
            [
              ["status", answer.status],
              ["says", cut(answer.spoken, 26)],
            ],
            answer,
            1,
          )
        : card(
            "a question",
            [
              ["home", who.home_id],
              ["it has", who.parts.map((p) => PART[p] ?? p).join(", ")],
            ],
            { home_id: who.home_id, working_parts: who.parts },
            1,
          ),
      code: stop ? [F.rt, "if self.stopped:", 2] : [F.rt, "def _answered(", 10],
    });
  }
  const skills = (offer?.result ?? []).map((x) => x.$item.split("@")[0]);
  if (offer) {
    const off =
        way === "skill-off"
          ? "switched off"
          : way === "skill-changed"
            ? "seal broken"
            : way === "no-mic"
              ? "needs a microphone"
              : "",
      has = who.parts.includes("mic");
    add({
      id: "shelf",
      who: "librarian",
      us: us.librarian,
      ok: skills.length > 0,
      title: skills.length
        ? "The skill shelf fetches the skills that work here."
        : ({
            "switched off": "The skill shelf has nothing that is switched on.",
            "seal broken": "The skill shelf finds that somebody changed the skill.",
            "needs a microphone": "The skill shelf has nothing that this patch can use.",
          }[off] ?? "The skill shelf has nothing for this patch."),
      got: card(
        "a question",
        [
          ["home", who.home_id],
          ["it has", who.parts.map((p) => PART[p] ?? p).join(", ")],
        ],
        offer.args,
        1,
      ),
      did: [
        ["Is the skill switched on?", way !== "skill-off"],
        ["Is its seal unbroken?", way === "skill-off" ? null : way !== "skill-changed"],
        ["Does the patch have the parts it needs?", off && way !== "no-mic" ? null : has],
      ],
      op: {
        k: "ticks",
        items: [
          ["on", way !== "skill-off"],
          ["seal", way === "skill-off" ? null : way !== "skill-changed"],
          ["microphone", off && way !== "no-mic" ? null : has],
        ],
      },
      gives: skills.length
        ? card(
            skills.length > 1 ? `${skills.length} skills` : "one skill",
            skills.slice(0, 3).map((s) => [s === "homie.lists" ? "household lists" : "skill", s]),
            { offered: offer.result.map((x) => x.$item) },
          )
        : card("an empty list", [["skills", "none"]], { offered: [] }),
      code: [F.reg, "def offered_on(", 14],
    });
  }
  if (plan) {
    const k = P?.kind,
      q = k === "ask" && /\?\s*$/.test(words),
      twin = k === "ask" && !q,
      long = k === "match" && !gate,
      broke = !!plan.raised,
      hit = k === "match",
      val = P?.value ?? "",
      rest = words.slice(val.length);
    add({
      id: "words",
      who: "interpreter",
      us: us.interpreter,
      ok: hit && !long,
      title: broke
        ? "The phrase match stumbles over a broken phrase."
        : long
          ? "The phrase match understands it, but the name is too long."
          : hit
            ? "The phrase match finds out what the words mean."
            : twin
              ? "The phrase match finds two skills that fit."
              : q
                ? "The phrase match hears a question, not an order."
                : skills.length
                  ? "The phrase match knows no phrase like this."
                  : "The phrase match has no phrases to try.",
      got: card(
        skills.length
          ? `the words, and ${skills.length} skill${skills.length > 1 ? "s" : ""}`
          : "the words, and no skill",
        [
          ["words", cut(words, 24)],
          ["skills", skills.join(", ") || "none"],
        ],
        plan.args,
      ),
      did: broke
        ? [
            ["Tries the phrases, one by one", true],
            ["Reads the phrase of the other skill", false],
          ]
        : hit
          ? [
              ["Tries the phrases, one by one", true],
              [/ is over$/.test(words) ? "One fits: “… is over”" : "One fits", true],
              long
                ? ["Is the name short enough for one line?", false]
                : val
                  ? [`Takes out the name: ${cut(val, 16)}`, true]
                  : ["There is no name to take out", true],
            ]
          : twin
            ? [
                ["Tries the phrases, one by one", true],
                ["Only one fits", false],
              ]
            : q
              ? [
                  ["One phrase fits", true],
                  ["It is a statement", false],
                ]
              : [
                  ["Tries the phrases, one by one", true],
                  ["One of them fits", false],
                ],
      op: hit
        ? { k: "pick", text: cut(words, 30), part: cut(val, 14), rest: long ? "" : rest, ok: !long }
        : {
            k: "pick",
            text: broke ? "add (?P<entry>.+" : cut(words, 30),
            part: "",
            rest: words,
            ok: false,
            why: broke ? "not a phrase" : twin ? "fits twice" : q ? "a question" : "no phrase fits",
          },
      gives: long
        ? card(
            "an answer",
            [
              ["status", answer.status],
              ["says", cut(answer.spoken, 26)],
            ],
            answer,
            1,
          )
        : hit
          ? card(
              "a plan",
              [["do", P.ability_id], ...(val ? [["with", val]] : [])],
              { kind: P.kind, item_id: P.item_id, ability_id: P.ability_id, value: P.value },
              1,
            )
          : broke
            ? card(
                "an error",
                [
                  ["error", plan.raised.type],
                  ["where", "inside homie"],
                ],
                plan.raised,
              )
            : card(
                "a question back",
                [
                  ["kind", k],
                  ["says", cut(P.question, 26)],
                ],
                { kind: k, question: P.question },
                1,
              ),
      code:
        broke || !hit
          ? [F.plan, "def _phrase_matches(", 26]
          : long
            ? [F.ans, "def fits(", 5]
            : [F.plan, "def _phrase_matches(", 26],
    });
    if (!hit)
      add({
        id: "catch",
        who: "dispatcher",
        ok: !broke,
        extra: true,
        title: broke ? "The line control catches the error." : "The line control has nothing to do, so it answers.",
        got: broke
          ? card(
              "an error",
              [
                ["error", plan.raised.type],
                ["where", "inside homie"],
              ],
              plan.raised,
            )
          : card(
              "a question back",
              [
                ["kind", k],
                ["says", cut(P.question, 26)],
              ],
              { kind: k, question: P.question },
              1,
            ),
        did: broke
          ? [
              ["Stops the work here", true],
              ["Puts one fixed sentence in its place", true],
              ["Writes down what happened", false],
            ]
          : [
              ["Skips the permission and the doing", true],
              ["Puts the sentence into an answer", true],
            ],
        op: broke
          ? { k: "turn", a: cut(plan.raised.type, 16), tool: "caught", b: "failed", bad: true }
          : { k: "turn", a: k, tool: "answer", b: fit?.args.answer.status ?? k },
        gives: broke
          ? card(
              "an answer",
              [
                ["status", answer.status],
                ["says", cut(answer.spoken, 26)],
              ],
              answer,
              1,
            )
          : card(
              "an answer",
              [
                ["status", fit.args.answer.status],
                ["says", cut(fit.args.answer.spoken, 26)],
              ],
              fit.args.answer,
              1,
            ),
        code: broke ? [F.rt, "except HandlerCrashError:", 2] : [F.rt, 'if plan.kind != "match"', 11],
      });
  }
  if (gate) {
    const v = G.verdict,
      say = {
        yes: "The permission gate stamps a yes that lasts a few seconds.",
        ask: "The permission gate wants a person's yes first.",
        no:
          G.reason === "private"
            ? "The permission gate says no: this is private."
            : "The permission gate says no: this is never allowed.",
      }[v];
    add({
      id: "gate",
      who: "officer",
      us: us.officer,
      ok: v === "yes",
      title: say,
      got: card("a plan", [["do", P.ability_id], ...(P.value ? [["with", P.value]] : [])], gate.args.request, 1),
      did:
        v === "yes"
          ? [
              ["The skill is switched on", true],
              ["It may do this kind of thing", true],
              ["Nothing leaves the home, and nobody else needs to agree", true],
            ]
          : v === "ask"
            ? [
                ["The skill is switched on", true],
                ["It comes from outside", true],
                ["A person has said yes", false],
              ]
            : [
                ["The skill is switched on", true],
                ["Everybody may hear it", false],
              ],
      op: {
        k: "stamp",
        a: P.ability_id.split(".").slice(-2).join("."),
        b: v,
        tone: v === "yes" ? "ok" : v === "ask" ? "ask" : "bad",
      },
      gives: card(
        v === "yes" ? "a yes" : v === "ask" ? "“ask first”" : "a no",
        [
          ["verdict", v],
          ["number", short(G.decision_id, 9)],
          v === "yes" ? ["good for", "5 seconds, once"] : ["reason", G.reason.replaceAll("_", " ")],
        ],
        G,
      ),
      code: [F.gate, "def _evaluate(", 35],
    });
  }
  if (did || note) {
    const full = note?.raised,
      rc = note?.args.receipt ?? one("receipt_for")?.result ?? "";
    if (note)
      add({
        id: "note",
        who: "undoclerk",
        us: us.undoclerk,
        ok: !full,
        title: full
          ? "The undo note can't be written: the disk is full."
          : "A note is written first, in case you say “undo”.",
        got: card(
          "what's about to happen",
          [
            ["patch", at],
            ["receipt", short(rc, 9)],
          ],
          note.args,
          1,
        ),
        did: [
          ["Has this receipt been seen before?", true, "No"],
          ["Writes the receipt on top of the notes", !full],
        ],
        op: { k: "drop", a: short(rc, 9), b: full ? "the disk is full" : `notes of the ${at}`, ok: !full },
        gives: full
          ? card(
              "a failure",
              [
                ["result", "failed"],
                ["reason", "storage full"],
              ],
              note.raised,
            )
          : card(
              "a go-ahead",
              [
                ["verdict", G.verdict],
                ["number", short(G.decision_id, 9)],
                ["noted", "yes"],
              ],
              { decision_id: G.decision_id, noted: true, receipt: rc },
              1,
            ),
        code: [F.undo, "def note(", 10],
      });
  }
  if (did) {
    const bad = R.status === "refused",
      why =
        {
          invalid_decision:
            G.verdict !== "yes" ? "isn't a yes" : way === "old-decision" ? "older than 5 s" : "used before",
          changed_item: "another version",
          undeclared_collection: "the skill is gone",
        }[R.reason] ?? "",
      rows = [
        ["verdict", G.verdict],
        ["number", short(G.decision_id, 9)],
        ...(P.value ? [["with", cut(P.value, 18)]] : []),
      ];
    const Q = {
      invalid_decision:
        G.verdict !== "yes"
          ? "The runner won't do it without a yes."
          : way === "old-decision"
            ? "The runner refuses: the yes is too old."
            : "The runner refuses: this yes was used before.",
      changed_item: "The runner refuses: the skill is another one now.",
    }[R.reason];
    add({
      id: "do",
      who: "operator",
      us: us.operator,
      ok: !bad,
      title: bad ? Q : "The runner checks the yes again, uses it up and starts.",
      got: card("a go-ahead", rows, { decision: G, input: did.args.run_input ?? did.args }, 1),
      did: [
        ["Is it still the same skill?", R.reason !== "changed_item"],
        ["Is it a yes, for exactly this?", R.reason === "changed_item" ? null : G.verdict === "yes"],
        ["Is it fresh, and not used yet?", R.reason === "changed_item" || G.verdict !== "yes" ? null : !bad],
      ],
      op: {
        k: "compare",
        a: `${G.verdict} ${short(G.decision_id, 7)}`,
        b: bad ? why : "fresh, not used",
        ok: !bad,
        tool: "",
      },
      gives: bad
        ? card(
            "a refusal",
            [
              ["result", R.status],
              ["reason", R.reason.replaceAll("_", " ")],
            ],
            R,
            1,
          )
        : listed || undone
          ? card(
              listed ? "a question for the records" : "one thing to take back",
              listed
                ? [["read", listed.args.collection]]
                : [
                    ["take back", short(undone.args.receipt_id || "nothing", 9)],
                    ["from", undone.args.collection],
                  ],
              (listed || undone).args,
            )
          : card(
              "one thing to save",
              [
                ["put", P.value],
                ["on the list", save?.args.collection ?? "shopping"],
                ["receipt", short(save?.args.receipt_id ?? "", 9)],
              ],
              save?.args ?? {},
            ),
      code: bad
        ? R.reason === "changed_item"
          ? [F.run, "if not decision.item_digest or", 2]
          : [F.run, "def _valid_decision(", 20]
        : [F.run, "def _checked(", 32],
    });
  }
  if (save) {
    const r = save.raised,
      S = save.result,
      unclear = way === "store-unclear",
      seen = !r && !S.added && S.entry_id,
      fresh = way === "already" || run.id === "typed", // a new message about something that is on the list
      gone = !r && !S.added && !S.entry_id;
    add({
      id: "record",
      who: "keeper",
      us: us.keeper,
      title: "The records station adds the time and a line for the home's log.",
      got: card(
        "one thing to save",
        [
          ["put", save.args.value],
          ["on the list", save.args.collection],
          ["receipt", short(save.args.receipt_id, 9)],
        ],
        save.args,
      ),
      did: [
        ["This home still exists", true],
        ["Adds the time", true],
        ["Adds a log line without your words", true],
      ],
      op: { k: "join", a: save.args.value, b: "+ time, + log line" },
      gives: card(
        "a sealed envelope",
        [
          ["entry", save.args.value],
          ["log line", "collection.add"],
          ["time limit", "2 seconds"],
        ],
        {
          home: save.args.home_id,
          collection: save.args.collection,
          value: save.args.value,
          dedupe: save.args.dedupe,
          receipt_id: save.args.receipt_id,
          audit_event: ["collection.add", `collection=${save.args.collection}`],
          deadline_s: 2.0,
        },
      ),
      code: [F.rec, "def add(", 21],
    });
    const t =
      r?.message === "storage full"
        ? "The store can't save it: the disk is full."
        : unclear
          ? "The store saves it, and runs out of time to say so."
          : r
            ? "The store can't get at the file: it's busy."
            : seen
              ? fresh
                ? "The store finds that it's on the list already."
                : "The store has seen this very message before."
              : gone
                ? "The store knows that this was undone."
                : "The store writes it into the home's locked file.";
    add({
      id: "store",
      who: "vault",
      us: us.vault,
      ok: !r,
      title: t,
      got: card(
        "a sealed envelope",
        [
          ["entry", save.args.value],
          ["log line", "collection.add"],
          ["time limit", "2 seconds"],
        ],
        save.args,
      ),
      did: r
        ? unclear
          ? [
              ["Writes the entry and the log line", true],
              ["Says so in time", false],
            ]
          : r.message === "storage full"
            ? [
                ["Opens the home's own file", true],
                ["Writes the entry", false],
              ]
            : [["Gets the file for itself, within 2 seconds", false]]
        : seen || gone
          ? [
              ["Is this receipt new?", fresh, fresh ? "Yes" : "No, seen before"],
              ...(fresh
                ? [["Is it on the list?", true, "Yes, already"]]
                : gone
                  ? [["Is its entry still there?", false, "No, it was undone"]]
                  : []),
              ["Writes only the log line", true],
            ]
          : [
              ["Is this receipt new?", true],
              ["Is it on the list already?", true, "No"],
              ["Writes the entry and the log line together", true],
            ],
      op: {
        k: "drop",
        a: save.args.value,
        b: unclear
          ? "saved, but too late"
          : r?.message === "storage full"
            ? "the disk is full"
            : r
              ? "the file is busy"
              : fresh
                ? "on the list already"
                : seen
                  ? "seen before"
                  : gone
                    ? "undone before"
                    : "asha-home’s file",
        ok: !r && !seen && !gone,
        soft: seen || gone,
      },
      gives: r
        ? card(
            "an error",
            [
              ["error", r.type],
              ["says", r.message],
            ],
            r,
          )
        : card(
            "what happened",
            [
              ["added", S.added ? "yes" : "no"],
              S.added ? ["entry", S.entry_id] : seen ? ["it was", "there already"] : ["it was", "undone before"],
            ],
            S,
          ),
      code: r ? ["harness/adapters/sqlcipher/files.py", "def map_db_error(", 8] : [F.store, "def append_entry(", 42],
    });
  }
  if (listed || undone) {
    const call = listed || undone,
      S = call.result,
      no = call.raised || (undone && !S.undone),
      ask = card(
        listed ? "a question for the records" : "one thing to take back",
        listed
          ? [["read", call.args.collection]]
          : [
              ["take back", short(call.args.receipt_id || "nothing", 9)],
              ["from", call.args.collection],
            ],
        call.args,
      );
    add({
      id: "record",
      who: "keeper",
      us: us.keeper,
      title: listed
        ? "The records station asks the store for the list."
        : "The records station asks the store to take the entry back.",
      got: ask,
      did: [
        ["This home still exists", true],
        listed ? ["Asks for this home's list only", true] : ["Allows ten minutes at most", true],
      ],
      op: { k: "send", a: listed ? "the list" : short(call.args.receipt_id || "nothing", 9), b: "the store" },
      gives: { ...ask, what: listed ? "a question" : "an order to take it back" },
      code: [F.rec, listed ? "def read(" : "def undo(", 12],
    });
    add({
      id: "store",
      who: "vault",
      us: us.vault,
      ok: !no,
      title: listed
        ? "The store reads the entries, in order."
        : no
          ? "The store finds nothing that it may take back."
          : "The store takes the entry out, and writes a line in the log.",
      got: ask,
      did: listed
        ? [["Reads this home's file and no other", true]]
        : [
            ["Is there an entry from this receipt?", !no],
            ["Is it unchanged, and not too old?", no ? null : true],
          ],
      op: listed
        ? {
            k: "join",
            a: `${S.length} ${S.length === 1 ? "entry" : "entries"}`,
            b: cut(and(S.map((e) => e.value)), 26),
          }
        : { k: "drop", a: "the entry", b: no ? "nothing to undo" : "taken out", ok: !no },
      gives: call.raised
        ? card("an error", [["error", call.raised.type]], call.raised)
        : listed
          ? card(
              "the list",
              S.length ? S.slice(0, 3).map((e, i) => [String(i + 1), cut(e.value, 20)]) : [["entries", "none"]],
              S,
            )
          : card(
              "what happened",
              [
                ["taken back", S.undone ? "yes" : "no"],
                ["reason", S.reason],
              ],
              S,
            ),
      code: [F.store, listed ? "def list_entries(" : "def undo_request(", 20],
    });
  }
  if (phrase) {
    const A = phrase.result,
      res = phrase.args.result ?? R ?? {};
    add({
      id: "sentence",
      who: "wordsmith",
      us: us.wordsmith,
      ok: way !== "store-unclear",
      title:
        A.status === "done"
          ? "The reply writer picks the sentence that is true."
          : "The reply writer picks the sentence for “it didn't work”.",
      got: card(
        "what happened",
        [
          ["result", res.status],
          ["reason", String(res.reason).replaceAll("_", " ")],
        ],
        res,
        1,
      ),
      did:
        A.status === "done"
          ? [
              ["Takes the skill's own reply", true],
              phrase.args.value
                ? [`Puts ${cut(phrase.args.value, 14)} into it`, true]
                : A.lines?.length
                  ? [`Adds the ${A.lines.length} entries`, true]
                  : ["Needs no name in it", true],
            ]
          : [
              ["Takes the skill's reply for a failure", true],
              ["Says why it failed", false],
            ],
      op: { k: "fill", a: A.status === "done" ? cut(phrase.args.value, 14) : "failed", b: cut(A.spoken, 34) },
      gives: card(
        "an answer",
        [
          ["status", A.status],
          ["says", cut(A.spoken, 26)],
        ],
        A,
        1,
      ),
      code: [F.ans, "def reply_text(", 14],
    });
  }
  if (fit) {
    const a = fit.args.answer,
      b = fit.result.patch_answer,
      has = fit.args.target.working_parts,
      W = [
        ["speech", !!b.spoken, !!a.spoken],
        ["text", !!b.shown, !!a.shown],
        ["light", b.signal !== "none", true],
      ].filter(([, , had]) => had);
    add({
      id: "fit",
      who: "announcer",
      us: us.announcer,
      title:
        b.spoken || b.shown
          ? "The fitter keeps what this patch can do."
          : "The fitter has only a light to answer with.",
      got: card(
        "an answer",
        [
          ["status", a.status],
          ["says", cut(a.spoken, 26)],
        ],
        a,
        1,
      ),
      did: [
        [
          `This patch has: ${has
            .filter((p) => p !== "mic")
            .map((p) => PART[p] ?? p)
            .join(", ")}`,
          true,
        ],
        ...W.map(([n, on]) => [`${n[0].toUpperCase()}${n.slice(1)}`, on, on ? "keep" : "leave out"]),
      ],
      op: { k: "trim", items: W.map(([n, on]) => [n, on]) },
      gives: card(
        "a fitted answer",
        [
          ...(b.spoken ? [["says", cut(b.spoken, 26)]] : b.shown ? [["shows", cut(b.shown, 26)]] : []),
          ["light", { ok: "green", ask: "amber", error: "red" }[b.signal] ?? "off"],
        ],
        b,
      ),
      code: [F.del, "def deliver(", 56],
    });
  }
  const back = turned
    ? card(
        "a refusal",
        [
          ["status", http],
          ["says", run.result.body.error],
        ],
        run.result.body,
      )
    : card(
        fit ? "a fitted answer" : "an answer",
        [
          ...(answer.spoken
            ? [["says", cut(answer.spoken, 26)]]
            : answer.shown
              ? [["shows", cut(answer.shown, 26)]]
              : []),
          ["light", { ok: "green", ask: "amber", error: "red" }[answer.signal] ?? "off"],
        ],
        answer,
      );
  add({
    id: "send",
    who: "receptionist",
    ok: !turned,
    title: turned ? "The connection turns the caller away." : "The connection sends it back down the same line.",
    got: back,
    did: turned
      ? [
          ["Doesn't open the line", true],
          ["Sends one number and one word", true],
        ]
      : [
          ["Sends it to the patch that asked", true],
          ["Tells the front desk that it has gone out", true],
        ],
    op: {
      k: "send",
      a: turned ? String(http) : cut(answer.spoken || answer.shown || "green light", 26),
      b: `the ${at}`,
    },
    gives: card(
      "you hear",
      turned
        ? [
            ["words", "none"],
            ["the patch knows", HTTP[http]],
          ]
        : [
            ["you hear", cut(answer.spoken || "nothing", 26)],
            ...(answer.shown ? [["you read", cut(answer.shown, 26)]] : []),
            [
              "you see",
              { ok: "a green light", ask: "an amber light", error: "a red light" }[answer.signal] ?? "no light",
            ],
          ],
      turned ? run.result : { spoken: answer.spoken, signal: answer.signal },
    ),
    code: turned ? [F.web, "except HttpAuthError as exc:", 2] : [F.web, "for reply in replies:", 4],
  });
  return out;
}
export { cut, and };
