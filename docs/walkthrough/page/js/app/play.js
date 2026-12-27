// Moving along: which request or job plays, one step on or back, and the guided way.
import { FLOW, POINTS, SCENES, TOUR } from "../data.js";
import { W, cap, get } from "../atlas/nodes.js";
import { LENGTH } from "../plant/paper.js";
import { TOUCH } from "../plant/touch.js";
import { forget } from "./calls.js";
import { drive, sync, wake } from "./frame.js";
import { ghost } from "./moves.js";
import { closeAll, startView } from "./over.js";
import { lay, shown, stops } from "./parts.js";
import { hideTray } from "./tray.js";
import { A, P, S, calm, clamp, drawn, flowNow, lasts, machineAt, nearDept, node, routeOf, scene, steps } from "./state.js";

// ---- what plays
export function choose(id) {
  P.route = routeOf(id) ?? routeOf("good");
  S.run = P.route.id;
  A.scenes.line.show(steps());
  forget();
}
export function job(id) {
  P.job = W.loops.find((x) => x.id === id) ?? W.loops[0];
  S.loop = P.job.id;
  forget();
}
export function take(id) {
  leave();
  choose(id);
  const at = Math.max(0, P.route.fork);
  Object.assign(S, { sel: null, i: at, view: "line", wideView: false });
  Object.assign(A, { from: at, go: 1, u: 0 });
  hideTray();
  sync({ push: true, fresh: true });
}

// ---- how each picture is walked through: how many stops, which one, how to go to one, and the name of each
const step = (list, key) => (k) => {
  const on = k === S[key] + 1 && !calm.matches;
  Object.assign(A, { from: on ? S[key] : k, go: on ? 0 : 1, u: 0 });
  S[key] = k;
  return get(`x:${list()[k].who}`).name;
};
const WALK = {
  real: {
    count: () => 100,
    at: () => Math.round((S.t / lasts(scene())) * 99),
    to: (k) => (S.t = (k / 99) * lasts(scene())),
  },
  touch: {
    count: () => TOUCH.length,
    at: () => TOUCH.indexOf(S.tp),
    to: (k) => (S.tp = TOUCH[k]),
    name: (k) => POINTS[TOUCH[k]].name,
  },
  device: {
    count: () => FLOW.length,
    at: () => Math.max(0, FLOW.findIndex((f) => f.id === S.fw)),
    to(k) {
      S.fw = FLOW[k].id;
      A.u = 0;
      if (get(node())?.kind === "firmware") S.open[S.open.length - 1] = `w:${S.tp}.${S.fw}`;
    },
    name: (k) => FLOW[k].title,
  },
  plant: {
    count: () => (nearDept() ? 1 : flowNow().edges.length),
    at: () => (nearDept() ? 0 : S.e),
    to: (k) => ((S.e = k), (A.u = 0)),
    name: (k) => get(`x:${flowNow().edges[k][1]}`).name,
  },
  line: {
    count: () => steps().length,
    at: () => S.i,
    to: step(steps, "i"),
    name: (k) => get(`x:${steps()[k].who}`).name,
  },
  loop: {
    count: () => P.job.steps.length,
    at: () => S.k,
    to: step(() => P.job.steps, "k"),
    name: (k) => get(`x:${P.job.steps[k].who}`).name,
  },
  inner: {
    count: () => stops().length,
    at: () => S.at,
    to(k) {
      S.at = k;
      const page = Math.floor(shown.all.indexOf(stops()[k]) / shown.per);
      if (page === S.pg || page < 0) return;
      S.pg = page;
      lay(node());
    },
    name: (k) => get(stops()[k]).name,
  },
};
const tourName = ({ at }) => {
  if (at.open) return `Inside: ${get(at.open).name}`;
  if (at.step) return get(machineAt(at.step)).name;
  if (at.fw) return cap(FLOW.find((f) => f.id === at.fw).title);
  return at.view ? "All machines" : "The house";
};
const GUIDED = { count: () => TOUR.length, at: () => S.tour, to: tourTo, name: (k) => tourName(TOUR[k]) };
export const walk = () => (S.tour !== null ? GUIDED : WALK[drawn()]);

export function go(k) {
  const way = walk();
  const to = clamp(k, 0, way.count() - 1);
  way.to(to);
  if (S.tour !== null) return;
  S.sel = null;
  sync({ fresh: drawn() === "device" && !!node() });
}
// In the house, one stop on is the next thing that happens.
const moments = (s) => {
  const inAct = (act) => [0.1, 0.35, 0.53, 0.95].map((part) => act.from + act.long * part);
  return [0, ...s.acts.flatMap(inAct), lasts(s)].sort((a, b) => a - b);
};
const toMoment = (t) => {
  Object.assign(S, { t, play: false, sel: null });
  sync();
};
const inHouse = () => drawn() === "real" && S.tour === null;
export const sceneAfter = () => SCENES[(SCENES.indexOf(scene()) + 1) % SCENES.length];
export function next() {
  const way = walk();
  const over = way.at() >= way.count() - 1;
  if (inHouse()) {
    const t = moments(scene()).find((x) => x > S.t + 0.001);
    if (t === undefined) S.sc = sceneAfter().id;
    return toMoment(t ?? 0);
  }
  if (over && S.tour !== null) return tourOver();
  if (over) return go(0);
  go(way.at() + 1);
}
export function prev() {
  if (inHouse()) return toMoment(moments(scene()).findLast((x) => x < S.t - 0.001) ?? 0);
  go(walk().at() - 1);
}
export function playOn(on) {
  const way = walk();
  if (on && way.at() >= way.count() - 1) go(0);
  S.play = on;
  A.rest = 0;
  drive();
  wake();
}

// ---- the guided way
export function tourTo(k) {
  const { at } = TOUR[k];
  const before = { layer: S.layer, picture: drawn(), i: S.i };
  if (S.run !== "good") choose("good");
  hideTray();
  closeAll();
  Object.assign(S, { tour: k, layer: at.layer, open: at.open ? [at.open] : [], secs: ["Overview"] });
  Object.assign(S, { sel: null, selKey: null, who: null, at: 0, pg: 0, wideView: false });
  if (at.view) S.view = at.view;
  if (at.flow) Object.assign(S, { flow: at.flow, e: 0 });
  if (at.tp) Object.assign(S, { tp: at.tp, fw: at.fw });
  if (at.sc) Object.assign(S, { sc: at.sc, t: calm.matches ? at.t : Math.max(0, at.t - 0.5) });
  if (at.step) S.i = steps().findIndex((s) => s.id === at.step);
  const same = drawn() === before.picture;
  const on = same && at.step && S.i > before.i && !calm.matches;
  if (!same) ghost(["real", "touch", "inside"].indexOf(at.layer) < ["real", "touch", "inside"].indexOf(before.layer) ? "out" : "in");
  Object.assign(A, { until: at.t ?? null, tour: k, from: on ? before.i : S.i, go: on ? 0 : 1 });
  Object.assign(A, { u: calm.matches ? LENGTH : 0, apart: at.open && !calm.matches ? 0 : 1 });
  sync({ fresh: true, push: k === 0 });
}
function tourOver() {
  leave();
  A.tour = null;
  startView(true);
}
export function leave() {
  if (S.tour === null) return;
  Object.assign(S, { tour: null, play: false });
  A.until = null;
}
