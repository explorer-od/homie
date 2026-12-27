// The recorded calls of what is playing, sorted by the part of homie that made them.
import { load } from "../data.js";
import { W, get, nodeFor } from "../atlas/nodes.js";
import { P, S, looping, stepAt } from "./state.js";

const JOBS = Object.fromEntries((await load("jobs")).map((job) => [job.id, job.calls]));
let byPart = new Map();
let byFile = new Map();
export function forget() {
  byPart = new Map();
  byFile = new Map();
}

const fileOf = (call) => call.at.split(":")[0];
export const allCalls = () => (looping() ? JOBS[S.loop] : P.route.run?.calls) ?? [];
export const partOf = (call) => (call.node ??= nodeFor(fileOf(call), call.fn) ?? "none");
const owner = (call) => call && (W.plant.own[fileOf(call)] ?? (/storage|sqlcipher/.test(call.at) ? "store" : null));

// The calls from one machine to another, in order: who asked, who answers, and the call.
export function between() {
  const all = allCalls();
  const known = new Map(all.map((c) => [c.n, c]));
  return all
    .map((call) => ({ from: owner(known.get(call.parent)) ?? "web", to: owner(call), call }))
    .filter(({ from, to }) => to && from !== to);
}

const FIND = {
  function: (n) => (c) => partOf(c) === n.id,
  machine: (n) => (c) => owner(c) === n.m.id,
  class: (n) => {
    const own = new Set([n.id, ...n.inside.flatMap((x) => [x, ...(get(x)?.inside ?? [])])]);
    return (c) => own.has(partOf(c));
  },
  wire: (n) => {
    const own = new Set(between().filter((x) => x.from === n.w.from && x.to === n.w.to).map((x) => x.call));
    return (c) => own.has(c);
  },
  block: (n) => {
    const outer = callsOf(n.fn)[0];
    return (c) => outer && c.parent === outer.n && (n.b.go ?? []).includes(partOf(c));
  },
};
FIND.module = FIND.class;
export function callsOf(id) {
  if (!byPart.has(id)) {
    const n = get(id);
    byPart.set(id, FIND[n?.kind] ? allCalls().filter(FIND[n.kind](n)) : []);
  }
  return byPart.get(id);
}

// The lines of a file that ran.
export function linesOf(file) {
  if (byFile.has(file)) return byFile.get(file);
  const lines = new Set();
  for (const call of allCalls())
    if (call.ran && fileOf(call) === file)
      for (const part of String(call.ran).split(",")) {
        const [first, last = first] = part.split("-").map(Number);
        for (let line = first; line <= last; line++) lines.add(line);
      }
  byFile.set(file, lines);
  return lines;
}
const HEAD_ONLY = ["if", "loop", "lock", "clock", "try", "with"];
export function ran(id) {
  const n = get(id);
  if (n?.kind !== "block") return callsOf(id).length > 0;
  const last = HEAD_ONLY.includes(n.b.k) && !n.b.group ? n.line : n.end;
  const lines = linesOf(n.file);
  for (let line = n.line; line <= last; line++) if (lines.has(line)) return true;
  return false;
}

// What a sheet may ask about the request that is playing.
export const playing = {
  get runName() {
    if (looping()) return P.job.title;
    return P.route.id === "good" ? "" : `the route “${P.route.name}”`;
  },
  get loop() {
    return looping() ? P.job : null;
  },
  callsOf,
  allCalls,
  ran,
  linesOf,
  stepAt,
  audit: () => P.route.end.log,
  logs: (id) => (looping() && ["x:jobs", "x:gate", "x:budget"].includes(id) ? P.job.log : []),
};
