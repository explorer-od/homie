// Where you are and what is playing. Everything the page shows follows from this.
import { ROUTES, SCENES } from "../data.js";
import { T, clamp } from "../plant/stage.js";
import { MACHINE_OF, W, get } from "../atlas/nodes.js";

export const $ = (id) => document.getElementById(id);
export const calm = matchMedia("(prefers-reduced-motion: reduce)");
export { T, clamp };

// The place. A copy of it is kept for each step back.
export const S = {
  layer: "real", // real, touch or inside
  open: [], // what is opened, one in the other
  sc: "add", // the scene, and its second
  t: 0,
  tp: "bathroom", // the touchpoint, and the step of its program
  fw: null,
  view: "plant", // inside: all machines, one request, or a job
  flow: "request", // the way through the plant, and its call
  e: 0,
  run: "good", // the request, and its step
  i: 0,
  loop: "engine-two", // the job, and its step
  k: 0,
  at: 0, // inside an opened thing: the stop, and the page of parts
  pg: 0,
  sel: null, // what is selected, and which of its places
  selKey: null,
  who: null, // the machine whose connections are shown
  secs: ["Overview"],
  wideView: false,
  play: false,
  tour: null,
};
// What moves, in parts of its way from 0 to 1 or in seconds. Not kept.
export const A = {
  ready: false,
  stage: null,
  scenes: {},
  u: 0,
  go: 1,
  from: 0,
  apart: 1,
  zoom: 0,
  close: 0,
  time: 0,
  hover: null,
  until: null,
};
// What is playing: one request with its steps, and one job.
export const P = { route: null, job: null, typed: null };

export const node = () => S.open.at(-1) ?? null;
export const scene = () => SCENES.find((s) => s.id === S.sc);
export const lasts = (s) => Math.max(...s.acts.map((a) => a.from + a.long)) + 0.4;
export const active = (act) => S.t >= act.from && S.t <= act.from + act.long + 0.4;
export const routeOf = (id) => (id === "typed" ? P.typed : ROUTES.find((r) => r.id === id));
export const steps = () => P.route.steps;
export const flowNow = () => W.ways.find((f) => f.id === S.flow);
export const nearDept = () => {
  const n = get(node());
  return n?.kind === "dept" ? n.dept : null;
};
// The call that is shown in the picture of all machines.
export const edgeNow = () => (nearDept() || S.who ? null : flowNow().edges[S.e]);
export const looping = () => S.layer === "inside" && S.view === "loop";
// The step of a request at which a machine works, or null.
export function stepAt(machine) {
  if (looping()) {
    const all = P.job.steps;
    return all.find((s, k) => s.who === machine && k >= S.k) ?? all.find((s) => s.who === machine) ?? null;
  }
  const now = steps()[S.i];
  return now.who === machine ? now : (steps().find((s) => s.who === machine && s.id !== "send") ?? null);
}
export const machineAt = (stepId) => `x:${MACHINE_OF[stepId]}`;

// Which picture is drawn.
const PICTURE = {
  scenario: "real",
  home: "plant",
  flow: "plant",
  loop: "loop",
  part: "device",
  firmware: "device",
};
export function drawn() {
  const n = get(node());
  if (!n) {
    if (S.layer === "inside") return S.view;
    return S.layer === "touch" && S.fw ? "device" : S.layer;
  }
  if (n.kind === "dept") return n.inside.some((x) => x.startsWith("x:")) ? "plant" : "inner";
  if (n.kind === "touch") return n.p.open ? "device" : "inner";
  return PICTURE[n.kind] ?? "inner";
}
