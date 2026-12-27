// What a part got, did and passed on, in the request that is playing.
import { h, p, btn, tree } from "../dom.js";
import { cap, get, nodeFor } from "../atlas/nodes.js";
import { inline } from "../atlas/md.js";
import { dl, many } from "./bits.js";

// One thing that was done, or a question that was answered on the way.
export function didList(rows) {
  const ANSWER = { true: " Yes.", false: " No.", null: " Not asked." };
  const FELL = { true: "", false: " It didn't work.", null: " Not reached." };
  return h(
    "ul.did",
    ...rows.map(([text, ok]) =>
      h(
        "li",
        { class: ok === false ? "bad" : ok === null ? "off" : null },
        text,
        h("b", (text.endsWith("?") ? ANSWER : FELL)[ok]),
      ),
    ),
  );
}

// Two cards back to back: before and after.
function twoSided(got, gives) {
  const face = (card, title) => h("div.face", h("small", title), h("b", cap(card.what)), dl(card.rows));
  const back = face(gives, "Passes on");
  const old = new Map(got.rows);
  [...back.querySelectorAll("dl > div")].forEach((row, i) => {
    const [name, value] = gives.rows[i] ?? [];
    row.classList.toggle("new", old.get(name) !== value);
  });
  const box = h("div.flip", h("div.turn", face(got, "Got"), back));
  const [front, behind] = box.querySelectorAll(".face");
  behind.inert = true;
  const turn = btn("Turn it over", () => {
    const over = box.classList.toggle("over");
    turn.textContent = over ? "Turn it back" : "Turn it over";
    front.inert = over;
    behind.inert = !over;
  });
  return h("div", box, turn, h("p.soft", "Marked lines are new or changed."));
}

const stepPart = (step) =>
  h(
    "div",
    twoSided(step.got, step.gives),
    h("h4", "Did"),
    didList(step.did),
    h(
      "details",
      h("summary", "The whole values"),
      h("div.tree", h("b", "Got"), tree(step.got.full), h("b", "Passes on"), tree(step.gives.full)),
    ),
    step.note ? h("p.soft", step.note) : "",
  );

const firmwarePart = (n) => {
  const card = ([what, rows]) => ({ what, rows });
  return h(
    "div",
    twoSided(card(n.f.got), card(n.f.gives)),
    h("h4", "Would do"),
    h("ul.did", ...n.f.did.map((text) => h("li", text))),
    h("p.soft", "By the plan. There is no program for the patch yet."),
  );
};

const touchPart = (n, go) =>
  h(
    "div",
    dl(["gets", "sends"].map((key) => [cap(key), h("span", ...inline(n.p.says[key][0], go))])),
    n.p.open
      ? h("ul.plain", ...n.inside.filter((x) => x.startsWith("w:")).map((x) => h("li", go(x), ` ${get(x).says}`)))
      : p(n.p.says.now[0]),
  );

const PLACE = { tool: "at the tool server", phone: "on the phone" };
const scenePart = (n) =>
  h(
    "div",
    ...n.s.acts
      .filter((act) => act.says || act.answer)
      .map((act) =>
        h(
          "div.act",
          h("b", `${cap(act.who ?? "homie")}, ${PLACE[act.at] ?? `at the ${act.at} patch`}`),
          dl([
            ["Says", act.says ? `“${act.says}”` : null],
            [act.plan ? "Would hear" : "Hears", act.answer ? `“${act.answer}”` : null],
            ["Sees", act.shown || null],
          ]),
        ),
      ),
  );

function callPart(call, title, open, ctx, go) {
  const asked = ctx.allCalls().filter((inner) => inner.parent === call.n);
  return h(
    "details",
    { open: open || null },
    h("summary", title),
    h(
      "div.tree",
      h("b", "Got"),
      tree(call.args ?? {}),
      h("b", "Did"),
      h(
        "ul.did",
        ...asked.slice(0, 8).map((inner) => {
          const id = nodeFor(inner.at.split(":")[0], inner.fn);
          return h("li", "Called ", id ? go(id, inner.fn) : inner.fn);
        }),
        asked.length ? "" : h("li", "Called nothing else that is recorded"),
      ),
      h("b", call.raised ? "Stopped with" : "Handed back"),
      call.raised ? p(`${call.raised.type}: ${call.raised.message}`) : tree(call.result ?? null),
    ),
  );
}

const ONE = ["function", "block"];
export function passed(n, ctx, go, step, calls) {
  if (step) return stepPart(step);
  if (n.kind === "firmware") return firmwarePart(n);
  if (n.kind === "touch") return touchPart(n, go);
  if (n.kind === "scenario") return scenePart(n);
  if (!calls.length) return p("The request that is playing doesn't use this connection.");
  return h(
    "div",
    p(`Called ${many(calls.length, "time")} in this request${ctx.runName ? `, ${ctx.runName}` : ""}.`),
    ...calls.slice(0, 8).map((call, i) => callPart(call, ONE.includes(n.kind) ? `Call ${i + 1}` : call.fn, !i, ctx, go)),
    calls.length > 8 ? h("p.soft", `${calls.length - 8} more calls like these.`) : "",
  );
}
