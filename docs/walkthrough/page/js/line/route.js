// A route: the list of steps from the first word to what you hear, for the good way and for each way it can go wrong.
import { steps, NAME, PARTS, ORDER } from "./steps.js";
import { ROUTES, route } from "./facts.js";
const card = (what, rows, full) => ({ what, rows, full, mark: 0 });
export function build(id, runs) {
  const good = steps(runs.good),
    r = route(id),
    run = runs[id] ?? null;
  if (id === "good") return { id, name: "All goes well", verdict: "ok", run: runs.good, steps: good, fork: -1 };
  let L;
  if (id === "offline") {
    const s = good[0];
    L = [
      {
        ...s,
        ok: false,
        title: "The patch can't reach homie.",
        did: [
          ["Turns the sound into words", null],
          ["Sends the message", false],
          ["Shows you that homie isn't there", null],
        ],
        op: { k: "send", a: "Shampoo is over", b: "homie", bad: true },
        gives: card(
          "a sign on the patch",
          [
            ["you see", "homie isn't there"],
            ["still works", "clock, timers, volume"],
          ],
          {
            by: "homie's plan for the patch",
            shows: "homie can't be reached",
            still_works: ["clock", "volume", "running timers"],
          },
        ),
      },
    ];
  } else if (id === "misheard") {
    const s = good[0];
    L = [
      {
        ...s,
        ok: false,
        title: "The patch hears another word.",
        did: [
          ["Turns the sound into words", null],
          ["Gets the right word", false],
        ],
        op: { k: "turn", a: "sound", tool: "speech to text", b: "Sham pool is over", bad: true },
        gives: card(
          "a wrong message",
          [
            ["words", "Sham pool is over"],
            ["homie would say", "Added Sham pool to the list."],
          ],
          {
            you_said: "Shampoo is over",
            heard: "Sham pool is over",
            homie_would_say: "Added Sham pool to the list.",
            way_out: "undo",
          },
        ),
      },
    ];
  } else if (id === "answer-lost") {
    const S = good.at(-1),
      again = steps(run),
      first = again[0],
      from = again.findIndex((s) => s.id === "store");
    L = [
      ...good.slice(0, -1),
      {
        ...S,
        ok: false,
        title: "The connection sends the answer, and the line is cut.",
        did: [
          ["Sends it to the patch that asked", false],
          ["Keeps it to send again", false],
        ],
        op: { k: "send", a: "Added Shampoo to the list.", b: "the bathroom", bad: true },
        gives: card(
          "you hear",
          [
            ["you hear", "nothing"],
            ["on the list", "Shampoo"],
          ],
          { arrived: false, on_the_list: true },
        ),
      },
      {
        ...first,
        id: "say",
        again: true,
        title: "The patch would send the same message again.",
        got: card(
          "no answer",
          [
            ["waited for", "the answer"],
            ["message", "b-1"],
          ],
          { waited_for: "b-1" },
        ),
        did: [
          ["Notices that no answer came", null],
          ["Sends the same message with the same number", null],
        ],
        op: { k: "send", a: "message b-1, again", b: "homie" },
        gives: card("the same message", first.gives.rows, first.gives.full),
        note: "This part of the patch isn't built yet. In the run a stand-in sends the message a second time. It goes through the same machines as before; the next step that differs is the store's.",
      },
      ...again.slice(from).map((s) => ({ ...s, again: true })),
    ];
  } else {
    L = steps(run);
    if (id === "again" || id === "undone")
      L[0] = {
        ...L[0],
        title:
          id === "again"
            ? "The patch sends the same message a second time."
            : "A message comes late, after you said “undo”.",
      };
  }
  let fork = L.findIndex((s) => s.id === r.at);
  if (fork < 0) fork = L.findIndex((s) => s.id === "do");
  return { ...r, run, steps: L, fork };
}
// Where the route leaves the good way: everything up to there is the same.
export const ending = (R) => {
  const s = R.steps.at(-1),
    rows = Object.fromEntries(s.gives.rows),
    sent = R.run?.result.sent?.at(-1);
  return {
    hear:
      R.id === "offline"
        ? "Nothing. By the plan, the patch shows that homie isn't there."
        : R.id === "misheard"
          ? "“Added Sham pool to the list.”"
          : sent
            ? sent.spoken
              ? `“${sent.spoken}”`
              : sent.shown
                ? `Nothing. The patch may show: “${sent.shown}”`
                : "Nothing. You see a light."
            : "Nothing. The line isn't opened.",
    rows,
    list: R.run
      ? R.run.changes.some((c) => c.where === "entries" && c.what === "added") ||
        ["already", "again", "answer-lost"].includes(R.id)
        ? "Shampoo is on the list."
        : "Nothing was added to the list."
      : "",
    lines: (R.run?.changes ?? []).filter((c) => c.where === "log").map((c) => c.row),
    undo: (R.run?.changes ?? []).some((c) => c.where === "settings" && c.key?.startsWith("undo")),
  };
};
export { NAME, PARTS, ORDER, ROUTES, route };
