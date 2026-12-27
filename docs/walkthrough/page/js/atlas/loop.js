// One recorded job, stop by stop: what goes into the loop, what each round does, and how it ends.
const card = (what, rows, full) => ({
    what,
    rows: rows.map(([k, v]) => [k, String(v ?? "")]),
    full: full ?? Object.fromEntries(rows),
  }),
  cut = (s, n = 60) => {
    s = String(s ?? "");
    return s.length > n ? `${s.slice(0, n - 1)}…` : s;
  },
  money = (n) => String(n);
export const ENDS = {
  finished: "The engine has said its last words",
  limit: "A limit was reached",
  waiting: "It waits for a person",
  failed: "The engine broke",
};
export function loopSteps(J) {
  const out = [],
    g = J.goal,
    add = (s) => out.push({ round: 0, ok: true, ...s }),
    past = g?.past ?? [],
    back = past.length > 0;
  if (back) {
    const s = past[0];
    add({
      at: "phone",
      machine: "desk",
      title:
        s.outcome.detail === "the person said no"
          ? "The phone says no."
          : "The phone says yes, and the job starts again.",
      got: card("a question", [["homie asks", `${s.ability_id}, “${s.value}”`]]),
      did: [
        ["Uses the answer once", true],
        ["Looks whether the skill or the address has changed", true],
        ["Looks whether the hour is over", true],
      ],
      gives: card("an answer", [["said", s.outcome.detail === "the person said no" ? "no" : "yes"]]),
      code: "d:harness/runner/jobs.py#Jobs.answer",
    });
    add({
      at: "operator",
      machine: "operator",
      ok: s.outcome.status === "done",
      title:
        s.outcome.status === "done"
          ? "The runner does exactly what was shown."
          : s.outcome.status === "uncertain"
            ? "The runner asks the tool, and no reply comes."
            : "The runner isn't asked. The job line writes down the no.",
      got: card("what was approved", [
        ["ability", s.ability_id],
        ["value", s.value],
      ]),
      did: [
        ["Runs it", s.outcome.status !== "refused"],
        ["Knows what came of it", s.outcome.status !== "uncertain"],
      ],
      gives: card("what happened", [
        ["status", s.outcome.status],
        ["reply", cut(s.outcome.detail)],
      ]),
      code: "d:harness/runner/jobs.py#Jobs._carry_out",
    });
  } else
    add({
      at: "interpreter",
      machine: "interpreter",
      title: "The phrase match knows no phrase for this. The switch sends it to the loop.",
      got: card("a request", [
        ["words", J.says],
        ["from", `the ${J.at} patch`],
      ]),
      did: [
        ["Compares it with every phrase", true],
        ["One of them fits", false],
      ],
      gives: card("a job", [
        ["to", "the job line"],
        ["words", J.says],
      ]),
      note: "A known phrase, like “Shampoo is over”, takes the straight track behind the loop and never meets the AI.",
      code: "d:harness/app/runtime.py#HomieRuntime._run_pipeline",
    });
  add({
    at: "accountant",
    machine: "accountant",
    ok: !J.stopped,
    title: J.stopped
      ? "The cost meter finds no money left."
      : "The cost meter sets money and time aside before anything runs.",
    got: card("a job", [["job so far", "0 spent"]]),
    did: [
      ["The job, the day and the total have room", !J.stopped],
      ["Writes the share down first, so a crash can't make it free", !J.stopped || null],
    ],
    gives: J.hold
      ? card(
          "a share",
          [
            ["money, at most", money(J.hold.cost)],
            ["time, at most", `${J.hold.seconds} seconds`],
          ],
          J.hold,
        )
      : card("a stop", [["why", "limit"]]),
    code: "d:harness/runner/job_budget.py#Budget.reserve",
  });
  if (g)
    add({
      at: "librarian",
      machine: "librarian",
      title: `The skill shelf lays out ${g.offers.length} tools that work here.`,
      got: card("a question", [["home and patch", J.at || "the same as before"]]),
      did: [
        ["Only skills that are switched on", true],
        ["Only what this patch has the parts for", true],
        ["Leaves out “undo”: an AI may not do that", true],
      ],
      gives: card(
        "the tools",
        g.offers.map((o) => [o.ability_id, cut(o.description, 46)]),
        g.offers,
      ),
      code: "d:harness/runner/jobs.py#Jobs._burst",
    });
  let last = back ? past.map((s) => `${s.ability_id}: ${s.outcome.status}`).join(", ") : "nothing yet",
    done = 0;
  J.turns.forEach((t, i) => {
    const r = i + 1,
      more = (o) => ({ round: r, ...o });
    add(
      more({
        at: "thinker",
        machine: "thinker",
        title: t.say
          ? `Round ${r}: the AI engine has what it needs and answers in words.`
          : `Round ${r}: the AI engine picks ${t.calls.length > 1 ? `${t.calls.length} actions` : "one action"}.`,
        got: card(
          "all it knows",
          [
            ["request", g.text],
            ["so far", last],
            ["tools", `${g.offers.length}`],
          ],
          g,
        ),
        did: [
          ["Reads the instruction, the request and the results", true],
          ["Can only name a tool. It can't do anything itself", true],
        ],
        gives: t.say
          ? card("its last words", [["says", t.say]])
          : card(
              t.calls.length > 1 ? "the names of tools" : "the name of a tool",
              t.calls.map((c) => [c.ability, c.value ? `“${c.value}”` : "nothing"]),
              t.calls.map(({ ability, value }) => ({ ability, value })),
            ),
        note: "In this recorded run a written script plays the AI.",
        code: "c:harness/adapters/adk/engine.py#AdkEngine",
      }),
    );
    const res = [];
    for (const c of t.calls) {
      const known = g.offers.some((o) => o.ability_id === c.ability),
        name = `${c.ability}${c.value ? `, “${cut(c.value, 20)}”` : ""}`;
      add(
        more({
          at: "cases",
          machine: "cases",
          ok: known,
          title: known
            ? "The job line checks what the engine asked for."
            : "The job line refuses: this tool was never offered.",
          got: card("the name of a tool", [
            ["asks for", c.ability],
            ["value", c.value || "nothing"],
          ]),
          did: [
            ["It isn't waiting for a person", true],
            ["It hasn't done this very thing already", true],
            ["The tool was offered", known],
            ["The value isn't too long", known ? true : null],
          ],
          gives: known
            ? card("a request to the gate", [["may it", name]])
            : card("a refusal", [
                ["status", c.status],
                ["why", c.detail || "not available"],
              ]),
          code: "d:harness/runner/jobs.py#Jobs._perform",
        }),
      );
      if (known && c.verdict) {
        add(
          more({
            at: "officer",
            machine: "officer",
            ok: c.verdict === "yes",
            title: {
              yes: "The permission gate says yes.",
              ask: "The permission gate says: ask a person first.",
              no: "The permission gate says no.",
            }[c.verdict],
            got: card("a request to the gate", [["may it", name]]),
            did: [
              ["The skill is on and unchanged", true],
              ["Homie allows this kind of action", c.verdict !== "no"],
              ["Nobody needs to be asked", c.verdict === "yes"],
            ],
            gives: card("a decision", [
              ["verdict", c.verdict],
              ["reason", String(c.reason).replaceAll("_", " ")],
            ]),
            code: "d:harness/gate/gate.py#Gate.decide",
          }),
        );
        if (c.verdict === "yes") {
          add(
            more({
              at: "operator",
              machine: "operator",
              ok: c.status === "done",
              title:
                {
                  done: "The runner does it, once.",
                  failed: "The runner tries, and it fails.",
                  refused: "The runner won't do it.",
                  uncertain: "The runner isn't sure that it happened.",
                }[c.status] ?? "The runner does it.",
              got: card("a yes", [["for", name]]),
              did: [
                ["The yes is fresh and fits", true],
                ["Does it once", c.status === "done"],
              ],
              gives: card(
                "what happened",
                [
                  ["status", c.status],
                  ["detail", cut(c.detail) || "nothing more"],
                ],
                { status: c.status, detail: c.detail, result: c.result },
              ),
              code: "d:harness/runner/runner.py#Runner.run",
            }),
          );
          done++;
        }
      }
      res.push(`${c.ability.split(".").pop()}${c.value ? ` ${cut(c.value, 14)}` : ""}: ${c.status}`);
    }
    if (res.length) last = res.join(", ");
  });
  const w = J.burst?.status === "waiting",
    st = J.stopped ? "limit" : J.raised ? "failed" : (J.burst?.status ?? "finished");
  if (J.raised)
    add({
      at: "thinker",
      machine: "thinker",
      round: 1,
      ok: false,
      title: "The AI engine can't be reached.",
      got: card(
        "all it knows",
        [
          ["request", g.text],
          ["tools", g.offers.length],
        ],
        g,
      ),
      did: [["Answers", false]],
      gives: card(
        "an error",
        [
          ["type", J.raised.type],
          ["says", J.raised.message],
        ],
        J.raised,
      ),
      code: "c:harness/ports/errors.py#EngineError",
    });
  if (w)
    add({
      at: "phone",
      machine: "desk",
      round: J.turns.length,
      title: "The loop stops, and a phone is asked. The question waits for an hour.",
      got: card("a question", [
        [
          "may it",
          J.turns
            .at(-1)
            .calls.map((c) => `${c.ability}, “${c.value}”`)
            .join("; "),
        ],
      ]),
      did: [
        ["Saves the job, so that a restart loses nothing", true],
        ["Writes the question itself. The AI has no say in its words", true],
      ],
      gives: card("a question for the phone", [
        ["waits", "one hour"],
        ["then", "it counts as no"],
      ]),
      code: "d:harness/runner/jobs.py#Jobs._ask",
    });
  if (!J.stopped)
    add({
      at: "settle",
      machine: "accountant",
      round: J.turns.length,
      ok: st !== "failed" && st !== "limit",
      title:
        st === "limit" && J.turns.length >= (J.max_rounds ?? 6)
          ? "Six rounds are over. The loop ends, finished or not."
          : "The cost meter puts back what wasn't used.",
      got: card(
        "how the loop ended",
        [
          ["because", ENDS[st]],
          ["rounds", `${J.turns.length} of ${J.max_rounds ?? 6}`],
        ],
        J.burst ?? {},
      ),
      did: [
        ["Counts what the engine really used", true],
        ["Puts the rest back", true],
      ],
      gives: card(
        "a bill",
        [
          ["cost", J.settle?.cost ?? 0],
          ["seconds", J.settle?.seconds ?? 0],
        ],
        J.settle ?? {},
      ),
      note: "The script costs nothing and takes no time, so most of these numbers are zero.",
      code: "d:harness/runner/job_budget.py#Budget.settle",
    });
  add({
    at: "wordsmith",
    machine: "wordsmith",
    round: J.turns.length,
    ok: J.sent?.signal !== "error",
    title: "The reply writer makes the answer.",
    got: card("how the job stands", [
      ["status", st],
      ["things done", done],
    ]),
    did: [
      ["Uses homie's own words when something is uncertain, waiting or over a limit", true],
      ["Otherwise uses the engine's words", st === "finished"],
    ],
    gives: card(
      "an answer",
      [
        ["says", J.sent?.spoken ?? ""],
        ["status", J.sent?.status ?? ""],
        ["light", J.sent?.signal ?? ""],
      ],
      J.sent ?? {},
    ),
    code: "m:harness/app/answers.py",
  });
  return out;
}
// Every way the loop can end, whatever the run that is playing does.
export const EXITS = [
  ["Finished", "The engine answers in words instead of naming a tool.", "engine-two"],
  ["Waiting", "The gate says “ask”. The job is saved, and starts again after a yes or a no.", "shop-ask"],
  ["Limit", "Six rounds, or no money or time left to set aside.", "engine-limit"],
  ["Failed", "The engine can't be reached, breaks, or takes more than 30 seconds.", "engine-down"],
];
