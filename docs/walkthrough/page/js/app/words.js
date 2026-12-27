// The words beside the picture: who works, what happens, and one more sentence.
import { h } from "../dom.js";
import { CLAIMS, POINTS, SCENES, TOUR, FLOW, WHY } from "../data.js";
import { KINDS, W, cap, deptOf, get, the } from "../atlas/nodes.js";
import { number } from "../atlas/where.js";
import { chip } from "../plant/icons.js";
import { iconOf, kindOf, short, tag } from "../sheet/bits.js";
import { proofTag } from "../sheet/proof.js";
import { callsOf, ran } from "./calls.js";
import { shown, stops } from "./parts.js";
import { gave, given } from "./say.js";
import { $, P, S, drawn, flowNow, node, scene, steps } from "./state.js";

const step = (k, all, name = "Step") => h("b.step", `${name} ${k + 1} of ${all}`);
const nameOf = (id) => h("strong", get(id).name);
export const COUNT = () => `${W.plant.machines.length} machines in ${W.plant.depts.length} departments`;
// A sentence of ours can be checked: its tag says how, and opens what stands behind it.
const claim = (key) => (CLAIMS.claims[key] ? proofTag(key) : "");

function real() {
  const s = scene();
  return {
    who: [number(`S:${s.id}`), h("span.context", `of ${SCENES.length}`), tag(s.state), h("span.context", s.proof)],
    say: s.title,
    more: s.line,
  };
}
const touch = () => ({
  who: [number(`T:${S.tp}`), tag(POINTS[S.tp].state)],
  say: POINTS[S.tp].name,
  more: POINTS[S.tp].says.now[0],
});
function device() {
  const k = Math.max(0, FLOW.findIndex((f) => f.id === S.fw));
  return {
    who: [step(k, FLOW.length), POINTS[S.tp].name, tag("plan")],
    say: FLOW[k].title,
    more: WHY.patch[FLOW[k].id]?.why ?? "",
  };
}
function plant() {
  const n = get(node());
  if (n?.kind === "dept") return { who: [number(n.id), "Department", claim(`department:${n.dept}`)], say: n.name, more: n.says };
  const way = flowNow();
  const [from, to, fn, part, , says] = way.edges[S.e];
  const asks = way.planned ? says : from === to ? says : `${way.id === "start" ? "starts" : "asks"} ${the(to)}`;
  let more = way.what;
  if (way.planned && from !== to) more = `To ${the(to)}.`;
  else if (S.e) more = h("span", h("code", fn), " ", says || get(part)?.says || "");
  return {
    who: [step(S.e, way.edges.length, "Call"), way.name, way.planned ? tag("plan") : claim(`flow:${way.id}`)],
    say: `${cap(the(from))} ${asks}.`,
    more,
  };
}
function line() {
  const now = steps()[S.i];
  const { id, name, verdict, why, end } = P.route;
  const last = S.i === steps().length - 1;
  const reason = WHY.request[now.id]?.why ?? "";
  let more = last ? `You hear: ${end.hears} ${why && id !== "good" ? why : ""}` : reason;
  if (id !== "good" && !last) more = `Route: ${name}. ${reason}`;
  const machine = `x:${now.who}`;
  return {
    who: [
      step(S.i, steps().length),
      number(machine),
      nameOf(machine),
      now.planned ? tag("planned") : claim(`step:${now.by}`),
      id !== "good" ? tag(verdict === "bad" ? "faulty" : verdict) : "",
    ],
    say: now.title,
    more,
  };
}
function loop() {
  const now = P.job.steps[S.k];
  const machine = `x:${now.who}`;
  const round = now.round ? `. Round ${now.round}` : "";
  return {
    who: [
      step(S.k, P.job.steps.length),
      number(machine),
      nameOf(machine),
      claim(`step:${now.by}`),
      h("span.context", `Scripted AI${round}`),
    ],
    say: now.title,
    more: now.note || (WHY.job[now.id]?.why ?? ""),
  };
}
function inner() {
  const n = get(node());
  const all = stops();
  const now = get(all[S.at]);
  const call = now && callsOf(now.id)[0];
  const where = n.kind !== "dept" && deptOf(n.id);
  let more = n.says ?? "";
  if (!all.length) more = "This is the smallest part.";
  else if (now && shown.all.some(ran))
    more = h(
      "span",
      h("b", `${S.at + 1} of ${all.length}: `),
      now.b ? "" : `${short(now)}. `,
      now.says ?? "",
      call ? ` Got ${given(call)}. Gave ${gave(call)}.` : "",
    );
  return {
    who: [chip(iconOf(n), kindOf(n), 28), number(n.id), h("span", KINDS[n.kind][1]), where ? h("span", where.name) : ""],
    say: short(n),
    more,
  };
}
const links = () => ({
  who: [chip(iconOf(get(S.who)), kindOf(get(S.who)), 28), number(S.who), get(S.who).name],
  say: `What ${the(S.who)} is connected to`,
  more: "An arrow points to the machine that is asked. Blue ones were used by this request. Press one to see what travels.",
});

const WORDS = { real, touch, device, plant, line, loop, inner };
export function words() {
  const picture = drawn();
  const said = S.who ? links() : WORDS[picture]();
  if (S.tour !== null)
    Object.assign(said, TOUR[S.tour], { who: [step(S.tour, TOUR.length, "Stop"), claim(`guide:${S.tour + 1}`)] });
  $("stage").dataset.view = picture;
  $("who").replaceChildren(...said.who.filter(Boolean));
  $("say").textContent = said.say;
  $("more").replaceChildren(said.more);
}
