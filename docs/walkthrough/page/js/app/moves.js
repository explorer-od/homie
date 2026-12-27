// Going into anything and back out: opening, one level up, from layer to layer, and the address of each place.
import { POINTS, SCENES, FLOW, ROUTES } from "../data.js";
import { W, get, up } from "../atlas/nodes.js";
import { LENGTH } from "../plant/paper.js";
import { hideTray } from "./tray.js";
import { closeAll } from "./over.js";
import { paint, sync } from "./frame.js";
import { places } from "./names.js";
import { choose, job, leave, take } from "./play.js";
import { $, A, P, S, active, calm, clamp, drawn, node, scene, steps } from "./state.js";

// ---- the way back
const trail = [];
const snap = () => ({ ...structuredClone(S), scroll: $("sheet").scrollTop, zoom: A.zoom });
let ownHistory = true;
export const last = () => trail.at(-1);
export function keepPlace() {
  trail.push(snap());
  try {
    history.replaceState(trail.at(-1), "", location.hash || "#");
  } catch {
    ownHistory = false;
  }
}
export function writeAddress(push) {
  try {
    if (push) history.pushState(snap(), "", address());
    else history.replaceState(history.state?.layer ? snap() : null, "", address());
  } catch {
    ownHistory = false;
  }
}
function restore({ scroll, zoom, ...place }) {
  const { run, loop } = S;
  Object.assign(S, place);
  if (run !== S.run) choose(S.run);
  if (loop !== S.loop) job(S.loop);
  Object.assign(A, { go: 1, u: LENGTH, apart: 1, zoom });
  closeAll();
  sync({ fresh: true });
  $("sheet").scrollTop = scroll;
}
export function back() {
  if (trail.length) {
    ghost("out");
    if (ownHistory && history.state) return history.back();
    return restore(trail.pop());
  }
  if (!S.open.length && !S.who) return;
  Object.assign(S, { open: S.open.slice(0, -1), who: null, secs: ["Overview"] });
  sync({ fresh: true });
}
globalThis.addEventListener("popstate", ({ state }) => {
  if (!A.ready) return;
  if (state?.layer) {
    const at = trail.findIndex((x) => JSON.stringify(x) === JSON.stringify(state));
    if (at >= 0) trail.length = at;
    restore(state);
  } else if (location.hash !== address()) {
    trail.length = 0;
    parse(location.hash.slice(1));
    sync({ fresh: true });
  }
});

// ---- each place has an address
const ADDRESS = {
  real: () => S.sc,
  touch: () => (S.fw ? `${S.tp}/${S.fw}` : S.tp),
  inside: () =>
    ({ plant: `plant/${S.flow}`, line: `line/${S.run}/${S.i + 1}`, loop: `loop/${S.loop}/${S.k + 1}` })[S.view],
};
export const address = () => `#${S.layer}/${ADDRESS[S.layer]()}${node() ? `~${encodeURIComponent(node())}` : ""}`;
const within = (text, list) => clamp((+text || 1) - 1, 0, list.length - 1);
const READ = {
  real: ([id]) => SCENES.some((s) => s.id === id) && Object.assign(S, { sc: id, t: 0 }),
  touch([id, fw]) {
    if (!POINTS[id]) return;
    const known = POINTS[id].open && FLOW.some((f) => f.id === fw);
    Object.assign(S, { tp: id, fw: known ? fw : null });
  },
  inside([view, id, number]) {
    S.view = ["plant", "line", "loop"].includes(view) ? view : "plant";
    if (view === "plant" && W.ways.some((f) => f.id === id)) Object.assign(S, { flow: id, e: 0 });
    if (view === "line") {
      if (ROUTES.some((r) => r.id === id)) choose(id);
      S.i = within(number, steps());
    }
    if (view === "loop") {
      if (W.loops.some((j) => j.id === id)) job(id);
      S.k = within(number, P.job.steps);
    }
  },
};
export function parse(hash) {
  const [place, opened] = hash.split("~").map(decodeURIComponent);
  const [layer, ...rest] = place.split("/");
  if (READ[layer]) {
    S.layer = layer;
    READ[layer](rest);
  }
  S.open = [];
  if (get(opened)) settle(opened);
}

// ---- opening
// What must be shown for this thing to be seen in its place.
const PLACE = {
  scenario: (n) => ({ layer: "real", sc: n.s.id, t: 0 }),
  touch: (n) => ({ layer: "touch", tp: n.p.id, fw: S.fw ?? "press" }),
  part: (n) => ({ layer: "touch", tp: n.parent.slice(2), fw: S.fw ?? "press" }),
  firmware: (n) => ({ layer: "touch", tp: n.at, fw: n.f.id }),
  flow: (n) => ({ layer: "inside", view: "plant", flow: n.f.id, e: 0 }),
  loop: () => ({ layer: "inside", view: "loop" }),
};
function settle(id) {
  const n = get(id);
  Object.assign(S, { open: [...S.open, id], at: 0, pg: 0, sel: null, selKey: null, who: null, secs: ["Overview"] });
  Object.assign(S, PLACE[n.kind]?.(n));
}
export function open(id) {
  const n = get(id);
  if (!n || node() === id) return;
  leave();
  if (n.kind === "layer") {
    hideTray();
    closeAll();
    return layer(id.slice(2));
  }
  keepPlace();
  ghost(up(id) === node() || !node() ? "in" : "out", places.get(S.selKey) ?? places.get(id));
  hideTray();
  closeAll();
  S.play = false;
  settle(id);
  A.apart = calm.matches ? 1 : 0;
  sync({ push: true, fresh: true });
}
export function neighbours(id) {
  keepPlace();
  Object.assign(S, { open: [], layer: "inside", view: "plant", who: id, sel: null, play: false });
  sync({ push: true, fresh: true });
}
// One level up: from a part to what it is in, from there to the department, the layer and the house.
export function upward() {
  const above = A.above;
  if (above && !above.startsWith("L:")) return open(above);
  const inLayer = S.layer === "touch" ? S.fw : S.layer === "inside" && (S.view !== "plant" || S.who);
  if (!node() && !inLayer) return layer("real");
  leave();
  keepPlace();
  ghost("out");
  Object.assign(S, { open: [], fw: null, view: "plant", who: null, sel: null });
  sync({ push: true, fresh: true });
}

// ---- from layer to layer, at the same moment of the same request
const DEPTH = { real: 0, touch: 1, inside: 2 };
// The steps of a request, by how far an act is.
const MOMENT = [
  [0.1, "press", "say"],
  [0.2, "record", "say"],
  [0.44, "send", "receive"],
  [0.6, "wait", "words"],
  [0.84, "receive", "send"],
  [1.01, "show", "send"],
];
const FW_AT = { say: "press", receive: "send", send: "receive" };
const now = () => scene().acts.find(active) ?? scene().acts[0];
const PLACES = { tool: "tools", phone: "phone" };

function toTouch(from) {
  if (from === "inside") {
    S.tp = S.view === "loop" ? "tools" : (P.route.run?.input.at ?? "bathroom");
    S.fw = POINTS[S.tp].open ? (FW_AT[steps()[S.i].id] ?? "wait") : null;
    return;
  }
  const act = now();
  S.tp = PLACES[act.at] ?? act.at;
  const part = clamp((S.t - act.from) / act.long);
  S.fw = POINTS[S.tp].open && S.t > 0.05 ? MOMENT.find(([until]) => part < until)[1] : null;
}
function toInside(from) {
  const act = from === "real" ? now() : (scene().acts.find((a) => a.at === S.tp) ?? {});
  const [kind, id] = act.run ? ["line", act.run] : from === "real" ? Object.entries(scene().down)[0] : ["line", "good"];
  if (kind === "loop") {
    job(id);
    return Object.assign(S, { view: "loop", k: 0 });
  }
  if (kind !== "line") return Object.assign(S, { view: "plant", flow: kind === "plan" ? `plan-${S.sc}` : id, e: 0 });
  choose(id);
  const part = clamp((S.t - (act.from ?? 0)) / (act.long ?? 1));
  const [, , step] = MOMENT.find(([until, fw]) => (from === "real" ? part < until : fw === S.fw)) ?? MOMENT[0];
  Object.assign(S, { view: "line", wideView: false, i: Math.max(0, steps().findIndex((s) => s.id === step)) });
  A.zoom = 1;
}
function toReal() {
  const own = SCENES.find((s) => s.acts.some((a) => a.run && a.run === S.run));
  if (own) S.sc = own.id;
  const act = scene().acts.find((a) => a.run === S.run) ?? scene().acts[0];
  const fw = S.fw ?? FW_AT[steps()[S.i].id] ?? "wait";
  const [until] = MOMENT.find(([, name]) => name === fw) ?? MOMENT[0];
  S.t = act.from + act.long * Math.max(0, until - 0.06);
}
export function layer(to) {
  leave();
  const { layer: from } = S;
  const deeper = !node() && DEPTH[to] >= DEPTH[from];
  if (to === from && !node()) {
    if (to === "real" || (to === "touch" ? !S.fw : S.view === "plant" && !S.who)) return;
    keepPlace();
    Object.assign(S, { fw: null, view: "plant", who: null });
  } else {
    ghost(deeper ? "in" : "out", to === "inside" ? places.get("L:inside") : null);
    keepPlace();
    Object.assign(S, { open: [], sel: null, who: null, play: false });
    if (to !== from) ({ real: toReal, touch: toTouch, inside: toInside })[to](from);
    S.layer = to;
  }
  sync({ push: true, fresh: true });
}
// Shows one request on its line.
export function follow(id) {
  keepPlace();
  Object.assign(S, { layer: "inside", open: [], who: null });
  take(id);
}
export function view(name) {
  leave();
  if (S.view !== name) ghost(name === "plant" ? "out" : "in");
  Object.assign(S, { view: name, sel: null });
  sync({ push: true, fresh: true });
}

// ---- pressing a name: once to see what it is, twice to go inside
export function press(s) {
  const key = s.key ?? s.id;
  if (S.sel === s.id && (S.selKey ?? key) === key) return open(s.id);
  const n = get(s.id);
  const picture = drawn();
  if (n?.kind === "scenario" && !node()) Object.assign(S, { sc: n.s.id, t: 0, play: !calm.matches });
  if (picture === "touch") S.tp = s.id.slice(2);
  if (picture === "line" && s.step >= 0) S.i = s.step;
  if (picture === "loop" && s.at) S.k = Math.max(0, P.job.steps.findIndex((x) => x.id === s.at));
  Object.assign(S, { sel: s.id, selKey: key });
  sync();
}
export function unselect() {
  Object.assign(S, { sel: null, selKey: null });
  sync();
}
export const pressWire = (id) => {
  if (S.sel === id) return open(id);
  Object.assign(S, { sel: id, selKey: null });
  sync();
};

// Leaving a picture: a copy of it grows or shrinks away while the next one comes in, so that it reads as one move.
export function ghost(way, at) {
  const view = $("view");
  if (!A.ready || calm.matches || !view.animate) return;
  paint();
  const copy = document.createElement("canvas");
  Object.assign(copy, { width: view.width, height: view.height, className: "ghost" });
  copy.getContext("2d").drawImage(view, 0, 0);
  copy.setAttribute("aria-hidden", "true");
  copy.style.transformOrigin = view.style.transformOrigin = at ? `${at.x}px ${at.y}px` : "50% 50%";
  view.after(copy);
  const [gone, begins] = way === "in" ? [1.9, 0.72] : [0.6, 1.35];
  const time = { duration: 480, easing: "cubic-bezier(.3,0,.2,1)" };
  copy
    .animate([{ opacity: 1 }, { opacity: 0, transform: `scale(${gone})` }], time)
    .finished.finally(() => copy.remove());
  view.animate([{ transform: `scale(${begins})` }, { transform: "none" }], time);
  $("spots").animate([{ opacity: 0 }, { opacity: 0, offset: 0.55 }, { opacity: 1 }], time);
}
