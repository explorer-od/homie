// What an opened thing looks like in the picture: its parts, in order, on one or more pages.
import { get, insideOf } from "../atlas/nodes.js";
import { shapeOf } from "../plant/inner.js";
import { iconOf, kindOf } from "../sheet/bits.js";
import { callsOf, ran } from "./calls.js";
import { A, S } from "./state.js";

// A lock, a time limit or a safety net round everything else is shown in front of what it guards.
const unwrap = (id) => {
  const n = get(id);
  const round = n?.kind === "block" && ["lock", "clock", "with", "try"].includes(n.b.k) && !n.b.group && n.b.in?.length;
  return round ? [id, ...insideOf(id).flatMap(unwrap)] : [id];
};
const byCall = (ids) => {
  const first = new Map(ids.map((x) => [x, callsOf(x)[0]?.n ?? Infinity]));
  return ids.toSorted((a, b) => first.get(a) - first.get(b));
};
// A machine shows its sockets, then its functions in the order they ran, what it keeps, and its files.
function machine(n) {
  const all = n.inside.map(get).filter(Boolean);
  const classes = all.filter((x) => x.kind === "class");
  const modules = all.filter((x) => x.kind === "module");
  const ports = classes.filter((x) => x.port || x.fits);
  const main = classes.find((x) => !x.port && !x.fits);
  const loose = ports.length ? [] : modules.flatMap((x) => x.inside.filter((y) => /^[dc]:/.test(y)));
  const functions = (main?.inside ?? loose).filter((x) => !get(x).name.startsWith("__") || callsOf(x).length);
  return [
    ...ports.map((x) => x.id),
    ...byCall(functions),
    ...(main?.keeps ?? []),
    ...all.filter((x) => !["class", "module"].includes(x.kind)).map((x) => x.id),
    ...modules.map((x) => x.id),
    ...(main ? [main.id] : []),
  ];
}
const ORDER = {
  machine,
  dept: (n) => n.inside,
  class: (n) => byCall(insideOf(n.id)),
  module: (n) => byCall(insideOf(n.id)),
  function: (n) => insideOf(n.id).flatMap(unwrap),
  block: (n) => insideOf(n.id).flatMap(unwrap),
};
export function picture(id) {
  const n = get(id);
  const parts = n ? (ORDER[n.kind]?.(n) ?? insideOf(id)) : [];
  return [...new Set(parts)].filter(get);
}

export let shown = { id: null, all: [], items: [], pages: 1, per: 1 };
export function lay(id) {
  const { W: width, H: height, small } = A.stage;
  const all = picture(id);
  const cols = Math.max(2, Math.min(6, Math.floor(width / (small ? 165 : 172))));
  const per = cols * Math.max(1, Math.min(3, Math.floor((height - 110) / 118)));
  const pages = Math.max(1, Math.ceil(all.length / per));
  S.pg = Math.min(S.pg, pages - 1);
  const items = all.slice(S.pg * per, S.pg * per + per);
  shown = { id, all, items, pages, per };
  const drawing = (x) => {
    const n = get(x);
    return { id: x, shape: shapeOf(n), icon: iconOf(n), kind: kindOf(n), ran: ran(x), planned: n.state === "planned" };
  };
  A.scenes.inner.open(items.map(drawing), ["function", "block"].includes(get(id).kind), Math.max(1, Math.min(cols, items.length)));
}
// The stops inside an opened thing: only the parts that ran in this request, if any did.
export const stops = () => {
  const used = shown.all.filter(ran);
  return used.length ? used : shown.all;
};
