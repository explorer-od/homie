// Draws the names over the picture: each is a button, none lies on another, and the arrows between machines go with them.
import { h } from "../dom.js";
import { TRAVELS } from "../data.js";
import { icon } from "../plant/icons.js";
import { number } from "../atlas/where.js";
import { W, cap, get, noOf } from "../atlas/nodes.js";
import { many } from "../sheet/bits.js";
import { callsOf } from "./calls.js";
import { labels, linked } from "./labels.js";
import { $, A, S, drawn } from "./state.js";

// Where each name points to, and its box, by the id and by the key of the name.
export const places = new Map();
const made = new Map();
let wires = [];
let hands = null; // what a press and a pointer do, given by the page

// Names that would lie over each other move up or down, by as little as it takes.
function apart(list, taken = []) {
  const { H: height } = A.stage;
  for (const one of list) {
    const beside = taken.filter((q) => one.x < q.x + q.w && q.x < one.x + one.w);
    const hits = (y) => beside.some((q) => y < q.y + q.h && q.y < y + one.h);
    if (hits(one.y)) {
      const free = beside
        .flatMap((q) => [q.y + q.h + 3, q.y - one.h - 3])
        .filter((y) => y > 2 && y + one.h < height - 2 && Math.abs(y - one.y) < 160 && !hits(y))
        .sort((a, b) => Math.abs(a - one.y) - Math.abs(b - one.y));
      one.y = free[0] ?? one.y;
    }
    taken.push(one);
  }
  return taken;
}
const covered = (id) => {
  const { hidden, offsetWidth: w, offsetHeight, offsetLeft, offsetTop } = $(id);
  return hidden || !w ? [] : [{ x: offsetLeft - 4, y: offsetTop, w: w + 8, h: offsetHeight }];
};
const move = (element, x, y) => (element.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`);

function button(key, s) {
  const el = h("button.spot", { type: "button", "data-go": s.id });
  const one = { el, tip: h("span.tip"), sig: "" };
  const hover = (id) => {
    A.hover = id;
    hands.wake();
  };
  el.onclick = (event) => {
    event.stopPropagation();
    hands.press(one.s);
  };
  el.onpointerenter = () => hover(one.s.id);
  el.onpointerleave = () => A.hover === one.s.id && hover(null);
  el.onfocus = () => el.matches?.(":focus-visible") && hover(one.s.id);
  made.set(key, one);
  $("spots").append(el);
  return one;
}
// Said again only when something about it has changed.
function write(one, s, faded, selected) {
  const flags = { name: s.name, now: s.now, tight: s.tight, fade: faded || s.faded, sel: selected, big: s.big };
  const sig = JSON.stringify([s.label, s.sub, s.cls, s.pin, flags]);
  if (sig === one.sig) return;
  one.sig = sig;
  const on = Object.keys(flags).filter((name) => flags[name]);
  one.el.className = ["spot", s.cls, ...on].filter(Boolean).join(" ");
  const plain = s.big || ["say", "answer"].includes(s.cls);
  one.tip.replaceChildren(plain ? "" : number(s.id), s.label, s.sub ? h("small", s.sub) : "");
  const pin = s.pin
    ? h(`span.pin${s.dash ? ".part" : ""}`, { style: `--c:${s.colour}` }, icon(s.pin, 18), s.mark ? h("i", s.mark) : "")
    : "";
  one.el.replaceChildren(pin, one.tip);
  one.el.setAttribute("aria-label", `${noOf(s.id)} ${s.label}${s.sub ? `. ${s.sub}` : ""}`.trim());
  if (s.big) {
    const scale = A.stage.scale(s.pos);
    one.el.style.width = `${Math.round(s.w * scale)}px`;
    one.el.style.height = `${Math.round(s.h * scale)}px`;
  }
  one.size = null;
}
function box(s, x, y, w, high) {
  if (s.big) return [x - w / 2, y - high / 2];
  const left = Math.max(4, Math.min(A.stage.W - w - 4, x - w / 2));
  if (s.below) return [left, y + 2];
  return [left, s.pin || s.low ? y - high / 2 : y - high];
}

export function paintNames() {
  const { stage } = A;
  const inPlant = drawn() === "plant";
  const centre = S.who ?? (inPlant ? A.hover : null);
  const friends = centre ? linked(centre) : null;
  const seen = new Set();
  const written = [];
  places.clear();
  for (const s of labels()) {
    const key = s.key ?? s.id;
    seen.add(key);
    const one = made.get(key) ?? button(key, s);
    one.s = s;
    const selected = S.sel === s.id && (S.selKey ?? key) === key;
    write(one, s, friends && !friends.has(s.id.startsWith("x:") ? s.id.slice(2) : ""), selected);
    const [x, y, inSight] = stage.at(s.pos.x, s.pos.y, s.pos.z);
    one.size ??= [one.el.offsetWidth || 44, one.el.offsetHeight || 44];
    const [w, high] = one.size;
    const [left, top] = box(s, x, y, w, high);
    one.el.hidden = !inSight || y < -30 || y > stage.H + 20;
    const place = { x, y, w };
    places.set(key, place);
    if (!places.has(s.id)) places.set(s.id, place);
    if (s.big || one.el.hidden || !(s.name || selected)) move(one.el, left, top);
    else {
      const first = selected ? 0 : s.now ? 1 : s.cls === "dept" ? 3 : 2;
      written.push({ x: left, y: top, w, h: high, el: one.el, first });
    }
  }
  const taken = apart(
    written.sort((a, b) => a.first - b.first),
    [...covered("lead"), ...covered("acts")],
  );
  for (const one of written) move(one.el, one.x, one.y);
  for (const [key, one] of made)
    if (!seen.has(key)) {
      one.el.remove();
      made.delete(key);
    }
  arrows(inPlant && centre?.startsWith("x:") ? centre.slice(2) : null);
  wireNames(taken);
}
export const remeasure = () => made.forEach((one) => (one.size = null));

// ---- arrows: from the machine that asks to the one that is asked
const svg = (name, more, ...kids) => {
  const element = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(more)) element.setAttribute(key, value);
  element.append(...kids);
  return element;
};
const INK = { on: "#1f4fd8", off: "#8893a6" };
const tip = ([name, fill]) =>
  svg(
    "marker",
    { id: `tip-${name}`, viewBox: "0 0 10 10", refX: 9, refY: 5, markerWidth: 8, markerHeight: 8, orient: "auto" },
    svg("path", { d: "M0 0L10 5L0 10z", fill }),
  );
const wiresOf = (machine) => Object.entries(W.wires).filter(([, w]) => w.from === machine || w.to === machine);
const on = (u, a, b, c) => (1 - u) ** 2 * a + 2 * u * (1 - u) * b + u * u * c;

function arrow([id, w], machine) {
  const [a, b] = [places.get(`x:${w.from}`), places.get(`x:${w.to}`)];
  if (!a || !b) return [];
  const out = w.from === machine;
  const [x1, y1, x2, y2] = [a.x, a.y + 22, b.x, b.y + 22];
  const mx = (x1 + x2) / 2 + (y2 - y1) * (out ? -0.12 : 0.12);
  const my = (y1 + y2) / 2 - Math.abs(x2 - x1) * 0.12 + (out ? 12 : -12);
  const used = callsOf(id).length > 0;
  const state = used ? "on" : "off";
  // What travels is written nearer to the other machine, where there is room.
  const middle = out ? 0.66 : 0.34;
  w.middle = [on(middle, x1, mx, x2), on(middle, y1, my, y2)];
  const line = svg("path", {
    fill: "none",
    class: state,
    stroke: INK[state],
    "stroke-width": S.sel === id ? 4 : 2,
    "marker-end": `url(#tip-${state})`,
    d: `M${x1} ${y1}Q${mx} ${my} ${x2} ${y2}`,
  });
  if (S.sel !== id) return [line];
  const u = (A.time % 1.6) / 1.6;
  return [line, svg("circle", { r: 6, cx: on(u, x1, mx, x2), cy: on(u, y1, my, y2) })];
}
function arrows(machine) {
  const all = machine ? wiresOf(machine).flatMap((wire) => arrow(wire, machine)) : [];
  if (all.length) $("wires").replaceChildren(svg("defs", {}, ...Object.entries(INK).map(tip)), ...all);
  else if ($("wires").firstChild) $("wires").replaceChildren();
}

// What travels between the chosen machine and its neighbours, one name for each connection.
export function nameWires() {
  for (const { el } of wires) el.remove();
  wires = S.who
    ? wiresOf(S.who.slice(2)).map(([id, w]) => {
        const used = callsOf(id).length;
        const travels = TRAVELS[id.slice(2)];
        const el = h(
          "button.spot.wire",
          {
            type: "button",
            "data-go": id,
            "aria-label": `${get(id).name}. ${get(id).says}`,
            onclick: () => hands.wire(id),
          },
          h(
            "span.tip",
            number(id),
            cap(travels?.gives ?? w.calls[0].fn.split(".").pop()),
            h("small", used ? `${many(used, "call")}, back comes ${travels?.gets ?? "the result"}` : "Not used by this request"),
          ),
        );
        el.classList.toggle("sel", S.sel === id);
        return { el, w, used };
      })
    : [];
  wires.sort((a, b) => b.used - a.used).forEach(({ el, used }, i) => el.classList.toggle("name", used > 0 && i < 9));
  $("spots").append(...wires.map(({ el }) => el));
}
function wireNames(taken) {
  for (const { el, w } of wires) {
    el.hidden = !w.middle;
    if (!w.middle) continue;
    const [wide, high] = [el.offsetWidth || 44, el.offsetHeight || 44];
    const [x, y] = w.middle;
    const one = { x: Math.max(4, Math.min(A.stage.W - wide - 4, x - wide / 2)), y: y - high / 2, w: wide, h: high };
    apart([one], taken);
    move(el, one.x, one.y);
  }
}
export const listen = (given) => (hands = given);
