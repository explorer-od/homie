// The page: one stage, three layers, and one way to go into anything and back out.
import { h, p, btn } from "../dom.js";
import { ABOUT, REPO, load } from "../data.js";
import { Stage, T, clamp, ease } from "../plant/stage.js";
import { Home, PATCH, HUB, PHONES, HOMEBASE, SHOP } from "../plant/home.js";
import { Touch, TOUCH } from "../plant/touch.js";
import { Device } from "../plant/device.js";
import { Line, IDS, PORTS } from "../plant/line.js";
import { Yard } from "../plant/yard.js";
import { Ring, RING } from "../plant/ring.js";
import { Inner, shapeOf } from "../plant/inner.js";
import { LENGTH, TOP, FRONT } from "../plant/paper.js";
import { icon, chip, KIND } from "../plant/icons.js";
import {
  W,
  world,
  get,
  up,
  path,
  insideOf,
  find,
  KINDS,
  BLOCK,
  STEP_OF,
  MACHINE_OF,
  machineOf,
  deptOf,
  nodeFor,
  cap,
  low,
  STATE,
} from "./nodes.js";
import { SCENARIOS, lasts } from "../plant/scenarios.js";
import { POINTS, FLOW } from "../plant/touchpoints.js";
import { build, ending, ROUTES, route } from "../line/route.js";
import { steps as stepsOf } from "../line/steps.js";
import { routesAt, VERDICT } from "../line/facts.js";
import { loopSteps, EXITS } from "./loop.js";
import { bench } from "./bench.js";
import { sheet as sections, tag, kindOf, iconOf, linker, short } from "./sheet.js";
const $ = (id) => document.getElementById(id),
  calm = matchMedia("(prefers-reduced-motion: reduce)"),
  keep = {
    get(k) {
      try {
        return localStorage.getItem(`homie-atlas-${k}`);
      } catch {
        return null;
      }
    },
    set(k, v) {
      try {
        localStorage.setItem(`homie-atlas-${k}`, v);
      } catch {
        /* only a nicety */
      }
    },
  };
// Where you are. Everything the page shows follows from this.
export const S = {
  layer: "real",
  sc: "add",
  t: 0,
  tp: "bathroom",
  fw: null,
  view: "plant",
  flow: "request",
  on: ["request"],
  e: 0,
  run: "good",
  i: 0,
  loop: "engine-two",
  k: 0,
  open: [],
  at: 0,
  pg: 0,
  sel: null,
  who: null,
  near: null,
  secs: ["Overview"],
  play: false,
};
const A = { ready: false, u: 0, go: 1, from: 0, apart: 1, zoom: 0, close: 0, time: 0, hover: null };
let st = null,
  V = {},
  runs = {},
  home = null,
  R = null,
  J = null,
  JS = null,
  SM = null;
const trail = [];
export const node = () => S.open.at(-1) ?? null,
  inside = () => S.layer === "inside";

// ---- the request that is playing
const typed = (run) => ({
  id: "typed",
  name: `“${run.title}”`,
  verdict: { done: "ok", ask: "part", unsupported: "part" }[run.result.sent?.at(-1)?.status] ?? "bad",
  run,
  steps: stepsOf(run),
  fork: 0,
});
function choose(id) {
  if (id === "typed" && !runs.typed) id = "good";
  S.run = id;
  const h1 = id.startsWith("good-") ? home.runs[id] : null;
  R =
    id === "typed"
      ? typed(runs.typed)
      : h1
        ? { id: "good", name: "All goes well", verdict: "ok", run: h1, steps: stepsOf(h1), fork: -1 }
        : build(id, runs);
  if (built.line) built.line.show(R.steps);
  cache = new Map();
  lines = new Map();
}
function job(id) {
  S.loop = id;
  J = W.loops.find((x) => x.id === id) ?? W.loops[0];
  JS = loopSteps(J);
  jobRun();
}
let engineRuns = null;
function jobRun() {
  jobCalls = engineRuns?.find((r) => r.id === S.loop)?.calls ?? null;
  cache = new Map();
  lines = new Map();
}
const built = {}; // each scene is drawn up the first time it is needed
let cache = new Map(),
  lines = new Map();
const looping = () => inside() && S.view === "loop",
  callList = () => (looping() ? jobCalls : R.run?.calls) ?? [];
let jobCalls = null;
const idOf = (c) => (c.node ??= nodeFor(c.at.split(":")[0], c.fn) ?? "none"),
  fileOwner = (f) => W.plant.own[f] ?? (/storage|sqlcipher/.test(f) ? "vault" : null);
function callsOf(id) {
  if (cache.has(id)) return cache.get(id);
  const n = get(id),
    all = callList();
  let out = [];
  if (n) {
    if (n.kind === "function") out = all.filter((c) => idOf(c) === id);
    else if (n.kind === "class" || n.kind === "module") {
      const own = new Set([id, ...n.inside.flatMap((x) => [x, ...(get(x)?.inside ?? [])])]);
      out = all.filter((c) => own.has(idOf(c)));
    } else if (n.kind === "machine") out = all.filter((c) => fileOwner(c.at.split(":")[0]) === n.m.id);
    else if (n.kind === "wire") {
      const by = new Map(all.map((c) => [c.n, c]));
      out = all.filter(
        (c) => fileOwner(c.at.split(":")[0]) === n.w.to && fileOwner(by.get(c.parent)?.at.split(":")[0]) === n.w.from,
      );
    } else if (n.kind === "block") {
      const b = n.b.go ?? [],
        P = callsOf(n.fn)[0];
      out = P ? all.filter((c) => c.parent === P.n && b.includes(idOf(c))) : [];
    }
  }
  cache.set(id, out);
  return out;
}
function linesOf(file) {
  if (lines.has(file)) return lines.get(file);
  const s = new Set();
  for (const c of callList())
    if (c.at.startsWith(`${file}:`) && c.ran)
      for (const r of String(c.ran).split(",")) {
        const [a, b = a] = r.split("-").map(Number);
        for (let i = a; i <= b; i++) s.add(i);
      }
  lines.set(file, s);
  return s;
}
const ran = (id) => {
  const n = get(id);
  if (!n) return false;
  if (n.kind === "block") {
    const L = linesOf(n.file);
    for (
      let i = n.line;
      i <= (["if", "loop", "lock", "clock", "try", "with"].includes(n.b.k) && !n.b.group ? n.line : n.end);
      i++
    )
      if (L.has(i)) return true;
    return false;
  }
  return callsOf(id).length > 0;
};
const stepAt = (m) => {
  if (looping()) return JS.find((s, k) => s.machine === m && k >= S.k) ?? JS.find((s) => s.machine === m) ?? null;
  const at = R.steps[S.i];
  return at && MACHINE_OF[at.id] === m ? at : (R.steps.find((s) => MACHINE_OF[s.id] === m && s.id !== "send") ?? null);
};
const ctx = {
  get runName() {
    return looping() ? J.title : R.id === "good" ? "" : `the way “${R.name}”`;
  },
  open: (id) => open(id),
  callsOf,
  allCalls: callList,
  ran,
  linesOf,
  stepAt,
  get loop() {
    return looping() ? J : null;
  },
  parts: () =>
    (callList().find((c) => c.fn === "FrontDoor.verify")?.result?.parts ?? ["mic", "speaker", "light"]).map(
      (x) => ({ mic: "microphone" })[x] ?? x,
    ),
  audit: () => ending(R).lines ?? [],
  logs: (id) =>
    looping() && ["x:cases", "x:officer", "x:accountant"].includes(id)
      ? J.log.map((x) => x.replace(/job=job-\w+/, "job=…"))
      : [],
  take: (id) => {
    S.open = [];
    S.layer = "inside";
    S.view = "line";
    take(id);
  },
  neighbours: (id) => neighbours(id),
};

// ---- what an opened thing looks like in the picture: its parts, in order
// A lock, a time limit or a safety net round everything else is shown in front of what it guards.
const unwrap = (id) => {
  const n = get(id);
  return n?.kind === "block" && ["lock", "clock", "with", "try"].includes(n.b.k) && !n.b.group && n.b.in?.length
    ? [id, ...insideOf(id).flatMap(unwrap)]
    : [id];
};
const RUNFIRST = (ids) => {
  const w = new Map(ids.map((x) => [x, callsOf(x)[0]?.n ?? Infinity]));
  return [...ids].sort((a, b) => w.get(a) - w.get(b));
};
export function picture(id) {
  const n = get(id);
  if (!n) return [];
  let L;
  if (n.kind === "machine") {
    const c = n.inside.map(get).filter(Boolean),
      cls = c.filter((x) => x.kind === "class"),
      mods = c.filter((x) => x.kind === "module"),
      port = cls.filter((x) => x.port || x.fits),
      main = cls.find((x) => !x.port && !x.fits),
      fns = main ? main.inside : port.length ? [] : mods.flatMap((x) => x.inside.filter((y) => /^[dc]:/.test(y))),
      rest = c.filter((x) => !["class", "module"].includes(x.kind)).map((x) => x.id);
    L = [
      ...port.map((x) => x.id),
      ...RUNFIRST(fns.filter((x) => !get(x).name.startsWith("__") || callsOf(x).length)),
      ...(main?.keeps ?? []),
      ...rest,
      ...mods.map((x) => x.id),
      ...(main ? [main.id] : []),
    ];
  } else if (n.kind === "class" || n.kind === "module") L = RUNFIRST(insideOf(id));
  else if (n.kind === "dept") L = n.inside;
  else if (n.kind === "function" || n.kind === "block") L = insideOf(id).flatMap(unwrap);
  else L = insideOf(id);
  return [...new Set(L)].filter((x) => get(x));
}
const ordered = (n) => ["function", "block"].includes(n.kind),
  STAY = {
    scenario: "real",
    layer: 1,
    home: 1,
    dept: "plant",
    flow: "plant",
    loop: "loop",
    part: "device",
    firmware: "device",
  };
const drawn = () => {
  const id = node(),
    n = id && get(id);
  if (!n) return S.layer === "real" ? "real" : S.layer === "touch" ? (S.fw ? "device" : "touch") : S.view;
  if (n.kind === "scenario") return "real";
  if (n.kind === "layer") return { "L:real": "real", "L:touch": "touch", "L:inside": "plant" }[id];
  if (n.kind === "home") return "plant";
  if (n.kind === "dept" && n.inside.some((x) => x.startsWith("x:"))) return "plant";
  if (n.kind === "flow") return "plant";
  if (n.kind === "loop") return "loop";
  if (["part", "firmware"].includes(n.kind) || (n.kind === "touch" && n.p.open)) return "device";
  return "inner";
};
let shown = { id: null, items: [], pages: 1, cols: 1 };
function openInner(id) {
  const all = picture(id),
    small = st.W < 560,
    cols = Math.max(2, Math.min(6, Math.floor(st.W / (small ? 165 : 172)))),
    rows = Math.max(1, Math.min(3, Math.floor((st.H - 110) / 118))),
    per = cols * rows,
    pages = Math.max(1, Math.ceil(all.length / per));
  S.pg = Math.min(S.pg, pages - 1);
  const cut = all.slice(S.pg * per, S.pg * per + per),
    n = get(id),
    c = Math.min(cols, cut.length <= cols ? cut.length || 1 : cols);
  shown = { id, all, items: cut, pages, per, cols: c };
  V.inner.open(
    cut.map((x) => {
      const q = get(x);
      return {
        id: x,
        shape: shapeOf(q),
        icon: iconOf(q),
        kind: kindOf(q),
        ran: ran(x),
        planned: q.state === "planned",
      };
    }),
    ordered(n),
    Math.max(1, c),
  );
}
// The stops inside an opened thing: only the parts that ran in this request, if any did.
const stops = () => {
  const L = shown.all ?? [],
    r = L.filter((x) => ran(x));
  return r.length ? r : L;
};

// ---- the names and pins in the picture
const near = new Map();
const SIGN = { works: "✓", part: "–", design: "", open: "?" },
  SC = { works: "var(--ok)", part: "var(--ask)", design: "var(--plan)", open: "var(--soft)" };
function spots() {
  const d = drawn(),
    out = [],
    small = st.small,
    V3 = (x, y, z) => new T.Vector3(x, y, z);
  if (d === "real") {
    const sc = scene();
    if (!small)
      for (const s of SCENARIOS)
        out.push({
          id: `S:${s.id}`,
          pos: V3(s.pin[0], 0.35, s.pin[1]),
          pin: s.icon,
          c: SC[s.state],
          mark: SIGN[s.state],
          dash: s.state === "design",
          label: s.title,
          sub: STATE[s.state][1],
          name: false,
          now: s.id === S.sc,
        });
    for (const [id, q] of Object.entries(PATCH)) {
      const a = sc.acts.find((x) => x.at === id && active(x)),
        t = a ? (S.t - a.from) / a.long : 0,
        said = a && a.says && t < 0.42 && !a.late,
        back = a && t > (a.late ? 0.6 : 0.84) && (a.answer || a.shown);
      out.push({
        id: `T:${id}`,
        pos:
          said || back
            ? V3(q.x + (id === "fridge" ? 1.2 : 2.6), q.y - 0.1, q.z + (id === "bathroom" ? 1.5 : 0.6))
            : V3(q.x, q.y + 0.75, q.z),
        label: said ? `“${a.says}”` : back ? (a.answer ? `“${a.answer}”` : a.shown) : q.name,
        name: !!(said || back) || (!S.play && !sc.acts.some(active) && !small),
        cls: said ? "say" : back ? "answer" : "",
        big: false,
      });
    }
    const f = sc.acts.find((x) => ["phone", "tool"].includes(x.at) && active(x));
    out.push(
      {
        id: "T:phone",
        pos: V3(PHONES.asha.x, 1.5, PHONES.asha.z),
        label:
          f?.at === "phone"
            ? (S.t - f.from) / f.long < 0.55
              ? `“${f.says}”`
              : `“${f.answer ?? ""}”`
            : "Approving phone",
        name: f?.at === "phone",
        cls: f?.at === "phone" ? "say" : "",
      },
      {
        id: "T:tools",
        pos: V3(SHOP.x, 1.7, SHOP.z),
        label: f?.at === "tool" ? ((S.t - f.from) / f.long < 0.55 ? `“${f.says}”` : `“${f.answer}”`) : "Tool server",
        name: f?.at === "tool",
        cls: f?.at === "tool" ? "say" : "",
      },
      {
        id: "L:inside",
        pos: V3(HUB.x, 2.35, HUB.z),
        label: "homie's computer",
        sub: "Press twice to go inside",
        name: !small || !!busy(sc),
        act: () => layer("inside"),
      },
    );
  }
  if (d === "touch")
    for (const id of TOUCH) {
      const g = V.touch.items[id];
      out.push({
        id: `T:${id}`,
        pos: V3(g.position.x, 2.05, 0),
        label: POINTS[id].name,
        name: !small || id === S.tp,
        now: id === S.tp,
        tight: st.W < 1250,
      });
    }
  if (d === "device") {
    const D = V.device,
      on = node() && get(node());
    for (const k of D.list)
      if (k !== "shell") {
        const q = D.at[k].position;
        out.push({
          id: `h:${S.tp}.${k}`,
          pos: V3(q.x, 0.42, 0.2),
          label: get(`h:${S.tp}.${k}`)?.name,
          name: !small || Math.abs(q.x - (D.spot(actives()[0] ?? "chip")?.x ?? 0)) < 2.4,
          now: actives().includes(k),
          tight: st.W < 1100,
        });
      }
    out.push({ id: "T:computer", pos: V3(D.hub.position.x, 0.42, 0.2), label: "homie's computer", name: !small });
    void on;
  }
  if (d === "plant") {
    const y = V.plant,
      nd = nearDept(),
      e = now();
    if (!nd)
      for (const q of W.plant.depts)
        out.push({
          id: `D:${q.id}`,
          pos: y.spot.get(`D:${q.id}`),
          label: q.name,
          name: !small || (e && [get(`x:${e[0]}`)?.dept, get(`x:${e[1]}`)?.dept].includes(q.id)),
          cls: "dept",
          tight: st.W < 1200,
        });
    else out.push({ id: `D:${nd}`, pos: y.spot.get(`D:${nd}`), label: get(`D:${nd}`).name, name: false, cls: "dept" });
    for (const m of W.plant.machines) {
      if (nd && m.dept !== nd) continue;
      const hot = e && (e[0] === m.id || e[1] === m.id);
      out.push({
        id: `x:${m.id}`,
        pos: nd ? y.spot.get(`x:${m.id}`).clone().setY(1.95) : y.spot.get(`x:${m.id}`),
        label: m.name,
        sub: nd ? (m.planned ? "Not built yet" : m.cls?.split(",")[0]) : "",
        name: !!nd || (!!hot && !S.who) || (S.who && linked().has(m.id)),
        now: hot && !nd,
        tight: st.W < 900,
        low: !nd,
      });
    }
  }
  if (d === "line") {
    const L = V.line,
      z = A.zoom,
      s = R.steps[S.i];
    if (z > 0.5) {
      const used = new Set(R.steps.map((x) => x.id));
      for (const id of IDS) {
        const q = L.at.get(id),
          me = (s.id === "catch" ? "dispatch" : s.id) === id;
        out.push({
          id: `x:${MACHINE_OF[id]}`,
          key: id,
          pos: V3(q.p.x, q.m.h + 0.95, q.p.z),
          label: id === "say" ? "The patch" : id === "send" ? "Connection, again" : get(`x:${MACHINE_OF[id]}`).name,
          name: me || (!small && [IDS[0], "store"].includes(id)),
          now: me,
          step: R.steps.findIndex((x) => x.id === id),
          faded: !used.has(id),
        });
      }
      if (!small)
        for (const q of PORTS)
          out.push({
            id: `c:${{ clock: "harness/ports/clock.py#ClockPort", engine: "harness/ports/engine.py#EnginePort", tools: "harness/ports/tools.py#ToolPort", store: "harness/ports/storage.py#StorePort" }[q.id]}`,
            pos: V3(q.x + 0.4, 1.5, q.z),
            label: `${q.port}: ${q.real}`,
            sub: q.idle ? "Not used by this request" : "",
            name: false,
          });
    } else {
      const m = L.at.get(s.id === "catch" ? "dispatch" : s.id),
        X = m.p.x,
        Z = m.p.z;
      out.push({
        id: `x:${MACHINE_OF[s.id]}`,
        pos: V3(X, m.m.h + 0.12, Z + 0.3),
        w: 2.4,
        h: 2.0,
        big: true,
        label: "Open this machine",
        name: false,
      });
      if (!small && A.go >= 1)
        out.push(
          {
            id: "q:got",
            pos: V3(X - 2.7, 1.75, Z + FRONT),
            big: true,
            w: 1.9,
            h: 1.7,
            label: "What it got",
            name: false,
            act: () => side("got"),
          },
          {
            id: "q:gives",
            pos: V3(X + 2.7, 1.75, Z + FRONT),
            big: true,
            w: 1.9,
            h: 1.7,
            label: "What it passes on",
            name: false,
            act: () => side("gives"),
          },
        );
    }
  }
  if (d === "loop") {
    const g = V.loop,
      s = JS[S.k];
    for (const id of Object.keys(RING)) {
      const q = g.spotOf(id);
      if (!q) continue;
      const m = { settle: "accountant", phone: "desk" }[id] ?? id,
        me = (s.at === "gone" ? "settle" : s.at) === id;
      out.push({
        id: `x:${m}`,
        key: `r-${id}`,
        pos: q,
        label: { settle: "Cost meter, again", phone: "Approving phone" }[id] ?? get(`x:${m}`).name,
        name: me || (!small && ["thinker", "interpreter", "wordsmith"].includes(id)),
        now: me,
        at: id,
      });
    }
    out.push({
      id: "l:job",
      pos: V3(0, 0.5, -0.4),
      label: s.round ? `Round ${s.round} of ${J.max_rounds ?? 6}` : "The loop",
      sub: J.hold ? `At most ${J.hold.seconds} seconds` : "",
      name: true,
    });
    if (!small)
      out.push({
        id: "y:request",
        pos: V3(6.6, 1.2, -7),
        label: "Known phrases go straight on",
        sub: "They never meet the AI",
        name: S.k === 0 || S.sel === "y:request",
      });
  }
  if (d === "inner") {
    const D = V.inner;
    shown.items.forEach((id, i) => {
      const n = get(id);
      out.push({
        id,
        pos: D.spot.get(id) ?? V3(0, 0, 0),
        label: n.name.length > 34 ? `${n.name.slice(0, 33)}…` : n.name,
        sub: n.kind === "block" ? BLOCK[n.b.k][1] : n.kind === "function" ? (n.owner ?? "") : KINDS[n.kind][1],
        name: true,
        tight: true,
        below: true,
        now: stops()[S.at] === id,
        i,
      });
    });
  }
  return out;
}
const active = (a) => S.t >= a.from && S.t <= a.from + a.long + 0.4,
  busy = (sc) =>
    sc.acts.some(
      (a) => a.kind !== "ask" && active(a) && (S.t - a.from) / a.long > 0.44 && (S.t - a.from) / a.long < 0.6,
    ),
  scene = () => SCENARIOS.find((s) => s.id === S.sc),
  actives = () =>
    ({
      press: ["talk", "light"],
      record: ["mic", "chip"],
      pack: ["chip"],
      send: ["chip"],
      wait: ["light"],
      receive: ["chip"],
      show: ["speaker", "light", "screen"],
      forget: ["chip"],
    })[S.fw] ?? [],
  nearDept = () => {
    const n = node() && get(node());
    return n?.kind === "dept" ? n.dept : null;
  },
  flowNow = () => W.flows.find((f) => f.id === S.flow) ?? W.flows[1],
  now = () => (S.on.length && !nearDept() && !S.who ? flowNow().edges[S.e] : null);
const made = new Map();
let spotList = [];
function paintSpots() {
  const L = spots(),
    box = $("spots"),
    seen = new Set(),
    links = A.hover && drawn() === "plant" ? linked(A.hover) : S.who ? linked() : null;
  spotList = L;
  near.clear();
  for (const s of L) {
    const key = s.key ?? s.id;
    seen.add(key);
    let e = made.get(key);
    if (!e) {
      const tip = h("span.tip");
      e = { el: h("button.spot", { type: "button", "data-go": s.id }), tip, sig: "" };
      e.el.onclick = (ev) => {
        ev.stopPropagation();
        press(e.s);
      };
      e.el.onpointerenter = () => {
        A.hover = e.s.id;
        wake();
      };
      e.el.onpointerleave = () => {
        if (A.hover === e.s.id) {
          A.hover = null;
          wake();
        }
      };
      e.el.onfocus = () => {
        if (e.el.matches?.(":focus-visible")) {
          A.hover = e.s.id;
          wake();
        }
      };
      made.set(key, e);
      box.append(e.el);
    }
    e.s = s;
    const m = s.id.startsWith("x:") ? s.id.slice(2) : null,
      fade = links && !(m ? links.has(m) : false),
      sel = S.sel === s.id && (S.selKey ?? key) === key,
      sig = [s.label, s.sub, s.name, s.now, s.cls, s.tight, s.pin, fade, sel, s.big, s.faded].join("|");
    if (sig !== e.sig) {
      e.sig = sig;
      e.el.className = `spot${s.name ? " name" : ""}${s.now ? " now" : ""}${s.cls ? ` ${s.cls}` : ""}${s.tight ? " tight" : ""}${fade || s.faded ? " fade" : ""}${sel ? " sel" : ""}${s.big ? " big" : ""}`;
      e.tip.replaceChildren(s.label ?? "", s.sub ? h("small", s.sub) : "");
      const pin = s.pin
        ? h(`span.pin${s.dash ? ".part" : ""}`, { style: `--c:${s.c}` }, icon(s.pin, 18), s.mark ? h("i", s.mark) : "")
        : "";
      e.el.replaceChildren(pin, e.tip);
      e.el.setAttribute("aria-label", `${s.label}${s.sub ? `. ${s.sub}` : ""}`);
      if (s.big) {
        const k = st.H / (2 * Math.tan((17 * Math.PI) / 360) * st.cam.position.distanceTo(s.pos));
        e.el.style.width = `${Math.round(s.w * k)}px`;
        e.el.style.height = `${Math.round(s.h * k)}px`;
      }
      e.size = null;
    }
    const [x, y, ok] = st.at(s.pos.x, s.pos.y, s.pos.z);
    if (!e.size) e.size = [e.el.offsetWidth || 44, e.el.offsetHeight || 44];
    const [w, hh] = e.size,
      X = s.big ? x - w / 2 : Math.max(4, Math.min(st.W - w - 4, x - w / 2)),
      Y = s.big || s.pin ? y - hh / 2 : s.below ? y + 2 : s.low ? y - hh / 2 : y - hh;
    e.el.style.transform = `translate(${Math.round(X)}px, ${Math.round(Y)}px)`;
    e.el.hidden = !ok || y < -30 || y > st.H + 20;
    near.set(key, [x, y, X, Y, w, hh]);
    if (!near.has(s.id)) near.set(s.id, near.get(key));
  }
  for (const [k, e] of made)
    if (!seen.has(k)) {
      e.el.remove();
      made.delete(k);
    }
  wires();
}
// ---- who talks to whom
const linked = (id = S.who) => {
  const m = id?.slice?.(2),
    out = new Set([m]);
  if (id?.startsWith("x:"))
    for (const w of Object.values(W.wires)) {
      if (w.from === m) out.add(w.to);
      if (w.to === m) out.add(w.from);
    }
  return out;
};
let wireSig = "";
function wires() {
  const svg = $("wires"),
    id = S.who ?? (drawn() === "plant" && A.hover?.startsWith("x:") ? A.hover : null);
  if (!id || drawn() !== "plant") {
    if (wireSig) {
      svg.replaceChildren();
      wireSig = "";
    }
    return;
  }
  const m = id.slice(2),
    E = Object.entries(W.wires).filter(([, w]) => w.from === m || w.to === m),
    kids = [];
  for (const [k, w] of E) {
    const a = near.get(`x:${w.from}`),
      b = near.get(`x:${w.to}`);
    if (!a || !b) continue;
    const x1 = a[0],
      y1 = a[1] + 22,
      x2 = b[0],
      y2 = b[1] + 22,
      bow = w.from === m ? -1 : 1,
      mx = (x1 + x2) / 2 + (y2 - y1) * 0.12 * bow,
      my = (y1 + y2) / 2 - Math.abs(x2 - x1) * 0.12 - 12 * bow,
      used = callsOf(k).length,
      e = document.createElementNS("http://www.w3.org/2000/svg", "path");
    e.setAttribute("fill", "none");
    e.setAttribute("stroke", used ? "#1f4fd8" : "#aab4c4");
    e.setAttribute("stroke-width", "2");
    e.setAttribute("d", `M${x1} ${y1}Q${mx} ${my} ${x2} ${y2}`);
    if (!used) e.setAttribute("class", "off");
    kids.push(e);
    if (S.sel === k) {
      e.setAttribute("stroke-width", "4");
      const u = (A.time % 1.6) / 1.6,
        c = document.createElementNS("http://www.w3.org/2000/svg", "circle");
      c.setAttribute("r", "6");
      c.setAttribute("cx", (1 - u) ** 2 * x1 + 2 * u * (1 - u) * mx + u * u * x2);
      c.setAttribute("cy", (1 - u) ** 2 * y1 + 2 * u * (1 - u) * my + u * u * y2);
      kids.push(c);
    }
    w.mid = [0.25 * x1 + 0.5 * mx + 0.25 * x2, 0.25 * y1 + 0.5 * my + 0.25 * y2];
  }
  svg.replaceChildren(...kids);
  wireSig = id;
}
function neighbours(id) {
  keepPlace();
  S.open = [];
  S.layer = "inside";
  S.view = "plant";
  S.who = id;
  S.sel = null;
  S.play = false;
  sync({ push: true, fresh: true });
}

// ---- pressing, opening, going back
function press(s) {
  hint(null);
  if (S.sel === s.id && (S.selKey ?? s.key ?? s.id) === (s.key ?? s.id)) return s.act ? s.act() : open(s.id);
  if (s.big && s.act) {
    S.sel = s.id;
    return s.act();
  }
  select(s);
}
function select(s) {
  S.sel = s.id;
  S.selKey = s.key ?? s.id;
  const n = get(s.id);
  if (n?.kind === "scenario" && !node()) {
    S.sc = n.s.id;
    S.t = 0;
    S.play = !calm.matches;
    S.sel = s.id;
  }
  if (n?.kind === "touch" && drawn() === "touch") S.tp = s.id.slice(2);
  if (drawn() === "line" && s.step >= 0) to(s.step, { quiet: true });
  if (drawn() === "loop" && s.at) {
    const k = JS.findIndex((q) => q.at === s.at);
    if (k >= 0) toLoop(k, true);
  }
  if (drawn() === "inner") {
    const k = stops().indexOf(s.id);
    if (k >= 0) S.at = k;
  }
  S.selKey = s.key ?? s.id;
  S.sel = s.id;
  sync();
}
export function unselect() {
  S.sel = S.selKey = null;
  card();
  wake();
}
const snap = () =>
  JSON.parse(JSON.stringify({ ...S, scroll: $("sheet").scrollTop, zoom: A.zoom, winY: globalThis.scrollY || 0 }));
let useHistory = true;
const keepPlace = () => {
  trail.push(snap());
  try {
    history.replaceState(trail.at(-1), "", location.hash || "#");
  } catch {
    useHistory = false;
  }
};
export function open(id) {
  const n = get(id);
  if (!n || node() === id) return;
  keepPlace();
  $("tray").hidden = true;
  closeAll();
  S.play = false;
  if (n.kind === "layer") {
    S.open = [];
    S.sel = null;
    return layer(id.slice(2));
  }
  const was = S.sel;
  void was;
  S.open = [...S.open, id];
  S.at = 0;
  S.pg = 0;
  S.sel = null;
  S.selKey = null;
  S.who = null;
  S.secs = ["Overview"];
  if (n.kind === "scenario") {
    S.layer = "real";
    S.sc = n.s.id;
    S.t = 0;
  }
  if (["touch", "part", "firmware"].includes(n.kind)) {
    S.layer = "touch";
    S.tp = n.kind === "touch" ? id.slice(2) : (n.at ?? id.slice(2).split(".")[0]);
    S.fw = n.kind === "firmware" ? n.f.id : (S.fw ?? "press");
  }
  if (n.kind === "flow") {
    S.flow = n.f.id;
    S.on = [n.f.id];
    S.e = 0;
    S.layer = "inside";
    S.view = "plant";
  }
  if (n.kind === "loop") {
    S.layer = "inside";
    S.view = "loop";
  }
  A.apart = calm.matches ? 1 : 0;
  sync({ push: true, fresh: true });
}
export function back() {
  if (!trail.length) {
    if (S.open.length) {
      S.open = S.open.slice(0, -1);
      S.secs = ["Overview"];
      return sync({ fresh: true });
    }
    return;
  }
  if (useHistory && history.state) return history.back();
  restore(trail.pop());
}
function restore(s) {
  const { scroll, zoom, winY, ...q } = s,
    r = S.run,
    l = S.loop;
  Object.assign(S, q);
  if (r !== S.run) choose(S.run);
  if (l !== S.loop) job(S.loop);
  A.go = 1;
  A.u = LENGTH;
  A.apart = 1;
  A.zoom = zoom ?? A.zoom;
  closeAll();
  sync({ fresh: true, still: true });
  $("sheet").scrollTop = scroll ?? 0;
  scrollTo?.(0, winY ?? 0);
}
globalThis.addEventListener("popstate", (e) => {
  if (!A.ready) return;
  if (e.state?.layer) {
    const k = trail.findIndex((x) => JSON.stringify(x) === JSON.stringify(e.state));
    if (k >= 0) trail.length = k;
    restore(e.state);
  } else if (location.hash.slice(1) !== address().slice(1)) {
    trail.length = 0;
    parse(location.hash.slice(1));
    sync({ fresh: true, still: true });
  }
});
// Each place has an address.
export const address = () => {
  const o = node(),
    b =
      S.layer === "real"
        ? `real/${S.sc}`
        : S.layer === "touch"
          ? `touch/${S.tp}${S.fw ? `/${S.fw}` : ""}`
          : S.view === "plant"
            ? `inside/plant/${S.flow}`
            : S.view === "loop"
              ? `inside/loop/${S.loop}/${S.k + 1}`
              : `inside/line/${S.run}/${S.i + 1}`;
  return `#${b}${o ? `~${encodeURIComponent(o)}` : ""}`;
};
export function parse(hash) {
  const [a, ...o] = hash.split("~"),
    P = decodeURIComponent(a).split("/"),
    id = o.length ? decodeURIComponent(o.join("~")) : null;
  if (P[0] === "real" && SCENARIOS.some((s) => s.id === P[1])) Object.assign(S, { layer: "real", sc: P[1], t: 0 });
  if (P[0] === "touch" && POINTS[P[1]])
    Object.assign(S, {
      layer: "touch",
      tp: P[1],
      fw: FLOW.some((f) => f.id === P[2]) && POINTS[P[1]].open ? P[2] : null,
    });
  if (P[0] === "inside") {
    S.layer = "inside";
    S.view = ["plant", "line", "loop"].includes(P[1]) ? P[1] : "plant";
    if (S.view === "plant" && W.flows.some((f) => f.id === P[2])) {
      S.flow = P[2];
      S.on = [P[2]];
      S.e = 0;
    }
    if (S.view === "line") {
      if (P[2] === "good" || route(P[2]) || home.runs[P[2]]) choose(P[2]);
      S.i = Math.max(0, Math.min(R.steps.length - 1, (+P[3] || 1) - 1));
    }
    if (S.view === "loop") {
      if (W.loops.some((j) => j.id === P[2])) job(P[2]);
      S.k = Math.max(0, Math.min(JS.length - 1, (+P[3] || 1) - 1));
    }
  }
  S.open = id && get(id) ? path(id).filter((x) => x === id) : [];
  if (S.open.length) {
    const n = get(id);
    if (["part", "firmware", "touch"].includes(n.kind)) {
      S.layer = "touch";
      S.tp = id.slice(2).split(".")[0];
      S.fw ??= "press";
    }
  }
}

// ---- going from layer to layer, at the same moment of the same request
export function layer(to) {
  if (to === S.layer && !node()) {
    if (to === "inside" && S.view !== "plant") {
      S.view = "plant";
      S.who = null;
      return sync({ push: true, fresh: true });
    }
    if (to === "touch" && S.fw) {
      S.fw = null;
      return sync({ push: true, fresh: true });
    }
    return;
  }
  if (to !== S.layer || node()) keepPlace();
  const from = S.layer;
  S.open = [];
  S.sel = null;
  S.who = null;
  S.play = false;
  S.layer = to;
  const sc = scene(),
    a = sc.acts.find(active) ?? sc.acts[0],
    u = clamp((S.t - a.from) / a.long);
  if (from === "real" && to === "touch") {
    S.tp = a.at === "tool" ? "tools" : a.at === "phone" ? "phone" : a.at;
    S.fw =
      POINTS[S.tp].open && S.t > 0.05
        ? u < 0.1
          ? "press"
          : u < 0.2
            ? "record"
            : u < 0.44
              ? "send"
              : u < 0.6
                ? "wait"
                : u < 0.84
                  ? "receive"
                  : "show"
        : null;
  }
  if (to === "inside" && from !== "inside") {
    const f = {
      undo: ["plant", "undo"],
      pair: ["plant", "grow"],
      tools: ["loop", "shop-ask"],
      steps: ["loop", "engine-two"],
    }[from === "real" ? S.sc : S.tp === "tools" ? "tools" : ""];
    if (f) {
      S.view = f[0];
      if (f[0] === "plant") {
        S.flow = f[1];
        S.on = [f[1]];
        S.e = 0;
      } else {
        job(f[1]);
        S.k = 0;
      }
    } else if (from === "real" && !["add", "two"].includes(S.sc)) {
      // A planned scenario has no matching execution trace.
      S.view = "plant";
      S.on = [];
      S.e = 0;
    } else {
      S.view = "line";
      A.zoom = 1;
      const id =
        from === "real" && ["kitchen", "fridge", "nightstand"].includes(a.at) && home.runs[`good-${a.at}`]
          ? `good-${a.at}`
          : from === "touch" && home.runs[`good-${S.tp}`]
            ? `good-${S.tp}`
            : "good";
      choose(id);
      const at =
        from === "real"
          ? u < 0.2
            ? "say"
            : u < 0.44
              ? "receive"
              : u < 0.6
                ? "words"
                : u > 0
                  ? "send"
                  : "say"
          : ({ receive: "send", show: "send", forget: "send", wait: "words", send: "receive" }[S.fw] ?? "say");
      S.i = Math.max(
        0,
        R.steps.findIndex((s) => s.id === at),
      );
      S.wideView = false;
    }
  }
  if (from === "inside" && to !== "inside") {
    const id = R.steps[S.i]?.id,
      patch = S.run.startsWith("good-") ? S.run.slice(5) : "bathroom";
    if (to === "touch") {
      S.tp = S.view === "loop" ? "tools" : patch;
      S.fw = POINTS[S.tp].open ? ({ say: "press", receive: "send", send: "receive" }[id] ?? "wait") : null;
    } else if (S.view === "loop") {
      const target = S.loop.startsWith("shop-") ? "tools" : "steps";
      if (S.sc !== target) S.t = 0;
      S.sc = target;
    } else if (S.view === "line" && ["add", "two"].includes(S.sc)) {
      const b = scene().acts[0];
      S.t = b.from + b.long * ({ say: 0.05, receive: 0.4, send: 0.62 }[id] ?? 0.52);
    }
  }
  if (from === "touch" && to === "real") {
    const b = scene().acts[0];
    S.t =
      b.from +
      b.long *
        ({ press: 0.05, record: 0.15, pack: 0.18, send: 0.35, wait: 0.52, receive: 0.7, show: 0.9, forget: 1 }[S.fw] ??
          0);
  }
  sync({ push: true, fresh: true });
}
// ---- moving along
export function to(i, { quiet = false } = {}) {
  const n = Math.max(0, Math.min(R.steps.length - 1, i)),
    step1 = n === S.i + 1 && !calm.matches;
  A.from = step1 ? S.i : n;
  A.go = step1 ? 0 : 1;
  A.u = calm.matches || n < S.i ? LENGTH : 0;
  S.i = n;
  if (!quiet) {
    S.sel = null;
    sync();
  }
}
export function toLoop(k, quiet) {
  const n = Math.max(0, Math.min(JS.length - 1, k));
  A.was = JS[S.k]?.at;
  A.go = n === S.k || calm.matches ? 1 : 0;
  A.u = 0;
  S.k = n;
  if (!quiet) {
    S.sel = null;
    sync();
  }
}
export function take(id) {
  const same = S.i;
  choose(id);
  const f = Math.max(0, R.fork);
  S.sel = null;
  A.from = f;
  A.go = 1;
  A.u = 0;
  S.i = f;
  S.view = "line";
  S.wideView = false;
  void same;
  $("tray").hidden = true;
  sync({ fresh: true });
}
const LEN = () => {
  const d = drawn();
  if (d === "inner") return [stops().length, S.at];
  if (d === "real") return [100, Math.round((S.t / lasts(scene())) * 99)];
  if (d === "touch") return [TOUCH.length, TOUCH.indexOf(S.tp)];
  if (d === "device")
    return [
      FLOW.length,
      Math.max(
        0,
        FLOW.findIndex((f) => f.id === S.fw),
      ),
    ];
  if (d === "plant") return nearDept() ? [1, 0] : [flowNow().edges.length, S.e];
  if (d === "loop") return [JS.length, S.k];
  return [R.steps.length, S.i];
};
export function go(k) {
  const d = drawn(),
    [n] = LEN();
  k = Math.max(0, Math.min(n - 1, k));
  hint(null);
  if (d === "real") {
    S.t = (k / 99) * lasts(scene());
    S.sel = null;
  } else if (d === "inner") {
    S.at = k;
    const id = stops()[k],
      pg = Math.floor((shown.all ?? []).indexOf(id) / shown.per);
    if (pg !== S.pg && pg >= 0) {
      S.pg = pg;
      openInner(node());
    }
    S.sel = null;
  } else if (d === "touch") S.tp = TOUCH[k];
  else if (d === "device") {
    S.fw = FLOW[k].id;
    A.u = 0;
    const o = node();
    if (o && get(o).kind === "firmware") {
      S.open[S.open.length - 1] = `w:${S.tp}.${S.fw}`;
      return sync({ fresh: true });
    }
  } else if (d === "plant") {
    S.e = k;
    A.u = 0;
  } else if (d === "loop") return toLoop(k);
  else return to(k);
  S.sel = null;
  sync();
}
function moments(s) {
  return [
    0,
    ...s.acts.flatMap((a) => [0.1, 0.35, 0.53, 0.95].map((fraction) => a.from + a.long * fraction)),
    lasts(s),
  ].sort((a, b) => a - b);
}
function next() {
  const d = drawn(),
    [n, k] = LEN();
  if (d === "real") {
    const s = scene(),
      m = moments(s).find((x) => x > S.t + 0.001);
    if (m === undefined) {
      const i = SCENARIOS.indexOf(s);
      S.sc = SCENARIOS[(i + 1) % SCENARIOS.length].id;
      S.t = 0;
    } else S.t = m;
    S.play = false;
    S.sel = null;
    return sync();
  }
  if (k >= n - 1) return d === "line" && R.id !== "good" ? take("good") : go(0);
  go(k + 1);
}
function prev() {
  const d = drawn(),
    [, k] = LEN();
  if (d === "real") {
    S.t = moments(scene()).findLast((x) => x < S.t - 0.001) ?? 0;
    S.play = false;
    S.sel = null;
    return sync();
  }
  go(k - 1);
}
function playing(on) {
  S.play = on;
  const [n, k] = LEN();
  if (on && drawn() === "real" && S.t >= lasts(scene())) S.t = 0;
  else if (on && k >= n - 1 && drawn() !== "real") (go(0), (S.play = true));
  A.rest = 0;
  drive();
  wake();
}

// ---- the words: one sentence, and only what is asked for
const cutTo = (s, n = 70) => {
    s = String(s ?? "");
    return s.length > n ? `${s.slice(0, n - 1)}…` : s;
  },
  parsed = (v) => {
    try {
      return JSON.parse(v);
    } catch {
      return v.slice(1, 40);
    }
  },
  brief = (v) =>
    v === undefined || v === null
      ? "nothing"
      : typeof v === "object"
        ? Array.isArray(v)
          ? v.length
            ? v
                .map((x) => (typeof x === "object" && x ? (x.$item?.split("@")[0] ?? x.$type ?? "…") : x))
                .slice(0, 4)
                .join(", ")
            : "an empty list"
          : (v.$item?.split("@")[0] ??
            v.$object ??
            v.$function ??
            (Object.entries(v)
              .filter(
                ([k, x], i, L) =>
                  !/^\$|digest|format|^now|_at$|_s$/.test(k) &&
                  (!/_id$/.test(k) || L.filter(([q]) => !/^\$|_id$|digest/.test(q)).length < 1) &&
                  x !== null &&
                  typeof x !== "object" &&
                  x !== "",
              )
              .slice(0, 3)
              .map(
                ([k, x]) => `${k.replaceAll("_", " ")}: ${cutTo(typeof x === "boolean" ? (x ? "yes" : "no") : x, 26)}`,
              )
              .join(", ") ||
              (v.$type ?? "a set of values")))
        : typeof v === "string"
          ? /^[{[]/.test(v)
            ? brief(parsed(v))
            : /^[0-9a-f]{24,}$/.test(v)
              ? `${v.slice(0, 8)}…`
              : `“${cutTo(v, 40)}”`
          : ({ true: "yes", false: "no" }[v] ?? String(v)),
  args = (c) =>
    cutTo(
      Object.entries(c.args ?? {})
        .filter(([k]) => k !== "deadline_s")
        .map(([k, v]) => `${k.replaceAll("_", " ")} ${brief(v)}`)
        .join(", ") || "nothing",
      110,
    );
function words() {
  const d = drawn(),
    o = node(),
    n = o && get(o);
  let who = [],
    say = "",
    more = "";
  if (S.who) {
    const m = get(S.who);
    who = [chip(iconOf(m), kindOf(m), 28), m.name];
    say = `Who talks to ${the(S.who)}?`;
    more = "Solid lines were used by this request. Press a neighbour, or pick a connection.";
  } else if (d === "real") {
    const s = scene();
    const index = SCENARIOS.indexOf(s) + 1;
    const source = s.recorded ? "Recorded run" : ["tools", "steps"].includes(s.id) ? "Scripted model" : "Illustration";
    who = [tag(s.state), h("span.context", index + " / " + SCENARIOS.length + " · " + source)];
    say = s.title;
    more = s.line;
  } else if (d === "touch") {
    const q = POINTS[S.tp];
    who = [tag(q.state)];
    say = q.name;
    more = q.now;
  } else if (d === "device") {
    const f = FLOW.find((x) => x.id === S.fw) ?? FLOW[0];
    who = [`${POINTS[S.tp].name}, step ${FLOW.indexOf(f) + 1} of ${FLOW.length}`, tag("plan")];
    say = f.title;
  } else if (d === "plant") {
    if (n?.kind === "dept") {
      who = ["Department"];
      say = n.name;
      more = n.says;
    } else if (S.on.length) {
      const f = flowNow(),
        e = f.edges[S.e];
      who = [`${f.name}, ${S.e + 1} of ${f.edges.length}`];
      say =
        e[0] === e[1]
          ? `${cap(the(`x:${e[0]}`))} ${e[5]}.`
          : `${cap(the(`x:${e[0]}`))} ${f.id === "start" ? "starts" : "asks"} ${the(`x:${e[1]}`)}.`;
      more = S.e ? h("span", h("code", e[2]), " ", e[5] || get(e[3])?.says || "") : f.what;
    } else {
      say = "How Homie is organized";
      more = "System overview. Select a department to see what it does.";
    }
  } else if (d === "line") {
    const s = R.steps[S.i];
    who = [
      h("strong", s.id === "say" ? "The patch" : get(`x:${MACHINE_OF[s.id]}`).name),
      h("span", deptOf(`x:${MACHINE_OF[s.id]}`)?.name ?? ""),
      s.state === "planned" ? tag("planned") : "",
      R.id !== "good" ? tag(R.verdict === "bad" ? "faulty" : R.verdict) : "",
    ];
    say = s.title;
    more =
      R.id !== "good" && S.i === R.steps.length - 1
        ? `You hear: ${ending(R).hear} ${R.why ?? ""}`
        : R.id !== "good"
          ? `The way “${R.name}”.`
          : S.i === R.steps.length - 1
            ? `You hear: ${ending(R).hear}`
            : "";
  } else if (d === "loop") {
    const s = JS[S.k];
    who = [h("strong", get(`x:${s.machine}`).name), h("span", "Scripted model · " + J.title)];
    say = s.title;
    more = s.note ?? "";
  } else {
    who = [
      chip(iconOf(n), kindOf(n), 28),
      h("span", KINDS[n.kind][1]),
      h("span", deptOf(o)?.name && n.kind !== "dept" ? deptOf(o).name : ""),
    ];
    const L = stops(),
      k = L[S.at],
      q = k && get(k),
      c = q ? callsOf(k) : [];
    say = n.kind === "function" ? short(n) : n.name;
    const any = (shown.all ?? []).some(ran);
    more = !L.length
      ? "This is the smallest part."
      : any && q
        ? h(
            "span",
            h("b", `${S.at + 1} of ${L.length}: `),
            q.kind === "block"
              ? `${BLOCK[q.b.k][1]}${c[0] || q.b.go?.length ? `: ${low(q.name)}` : ""}. `
              : `${short(q)}. `,
            c[0]
              ? h(
                  "span",
                  `Got ${args(c[0])}. Gave ${c[0].raised ? `an error, ${c[0].raised.type}` : brief(c[0].result)}.`,
                )
              : q.kind === "block"
                ? h("code", cutTo(q.b.t, 90))
                : "",
          )
        : (n.says ?? "");
  }
  $("stage").dataset.view = d;
  $("who").replaceChildren(...who.filter(Boolean));
  $("say").textContent = say;
  $("more").replaceChildren(more);
}
const plainFn = (s) => s.replace(/^_+/, "").replaceAll("_", " ");
function crumbs() {
  const o = node(),
    here =
      o ??
      S.who ??
      (S.layer === "real"
        ? `S:${S.sc}`
        : S.layer === "touch"
          ? S.fw
            ? `w:${S.tp}.${S.fw}`
            : `T:${S.tp}`
          : S.view === "loop"
            ? `x:${JS[S.k].machine}`
            : S.view === "line"
              ? `x:${MACHINE_OF[R.steps[S.i].id]}`
              : "L:inside"),
    P = path(here),
    box = $("crumbs");
  box.replaceChildren(
    ...P.flatMap((id, i) => {
      const n = get(id),
        t = id === "root" ? "homie" : cutTo(n.name, 34);
      return [
        i ? h("i", "›") : "",
        i === P.length - 1
          ? h("b", { "aria-current": "page" }, t)
          : btn(t, () => (id === "root" ? open("root") : open(id))),
      ];
    }),
  );
  box.scrollLeft = 99999;
  A.here = here;
  if (!$("tree").hidden) treeView();
}
function acts() {
  const d = drawn(),
    L = [],
    G = [],
    add = (t, f, o = {}) => L.push(btn(t, f, o));
  if (S.who)
    add("Close the connections", () => {
      S.who = null;
      S.sel = null;
      back2();
    });
  else if (node()) {
    add(trail.length ? "Back out" : "Close", back);
    if (shown.pages > 1 && d === "inner")
      add(`More parts, page ${S.pg + 1} of ${shown.pages}`, () => {
        S.pg = (S.pg + 1) % shown.pages;
        openInner(node());
        sync();
      });
    if (get(node()).kind === "machine") add("Who talks to it?", () => neighbours(node()));
  } else if (d === "real") {
    add(`All ${SCENARIOS.length} scenarios`, () => tray("scenes"));
  } else if (d === "touch") add("Open it", () => (POINTS[S.tp].open ? open(`T:${S.tp}`) : open(`T:${S.tp}`)));
  else if (d === "device") {
    add("Out to all touchpoints", () => {
      S.fw = null;
      sync({ fresh: true });
    });
    add("The code for this step", () => {
      open(`w:${S.tp}.${S.fw}`);
      section("Code", true);
    });
  } else {
    const z = (v, t) =>
      G.push(
        btn(
          t,
          () => {
            S.view = v;
            S.wideView = v === "line" ? !!S.wideView : S.wideView;
            S.sel = null;
            sync({ push: true, fresh: true });
          },
          { "aria-pressed": String(S.view === v) },
        ),
      );
    z("plant", "The plant");
    z("line", "One request");
    z("loop", "The AI loop");
    if (d === "plant") add("How it all works", () => tray("flows"));
    if (d === "line") {
      add(S.wideView ? "Go close" : "Whole line", () => {
        S.wideView = !S.wideView;
        S.sel = null;
        sync();
      });
      const n = routesAt(R.steps[S.i].id).length;
      add(R.id !== "good" ? "Other ways" : n ? `What if? (${n})` : "What if?", () => tray("ways"));
      add("Timeline", () => tray("time"));
    }
    if (d === "loop") add("Other jobs", () => tray("jobs"));
  }
  $("acts").replaceChildren(
    ...(G.length ? [h("div.group", { role: "group", "aria-label": "View" }, ...G)] : []),
    h("div.row", ...L),
  );
}
const the = (id) => {
    const n = get(id).name;
    return n === "Records" ? "records" : n === "Fit to the patch" ? "the fitter" : `the ${low(n)}`;
  },
  back2 = () => (trail.length ? back() : sync({ fresh: true }));
function drive() {
  const [n, k] = LEN(),
    one = n < 2;
  $("track").max = n - 1;
  $("track").value = k;
  $("track").setAttribute("aria-valuetext", $("say").textContent);
  $("back").disabled = one || k <= 0;
  $("next").disabled = one;
  $("track").disabled = one;
  $("play").disabled = one;
  $("play").textContent = S.play ? "Pause" : "Play";
  $("play").setAttribute("aria-pressed", String(S.play));
  $("next").textContent =
    k >= n - 1 && !one
      ? drawn() === "real"
        ? "Next scenario"
        : drawn() === "line" && R.id !== "good"
          ? "All goes well"
          : "Again"
      : "Next";
  for (const b of $("layers").children) b.setAttribute("aria-pressed", String(b.dataset.layer === S.layer));
}

// ---- the card beside the thing
const rows = (c, n = 3) =>
    h("dl.rows", ...c.rows.slice(0, n).map(([a, b]) => h("div", h("dt", a), h("dd", cutTo(b, 60))))),
  did = (L) =>
    h(
      "ul.did",
      ...L.map(([t, ok, more]) =>
        h("li", { class: ok === false ? "bad" : ok === null ? "off" : null }, t, more ? h("small", ` ${more}`) : ""),
      ),
    );
const gdp = (s) =>
  h(
    "div.gdp",
    h("div", h("h4", "Got"), p(cap(s.got.what)), rows(s.got)),
    h("div", h("h4", "Did"), did(s.did)),
    h("div", h("h4", "Passes on"), p(cap(s.gives.what)), rows(s.gives)),
  );
function card() {
  const el = $("card"),
    id = S.sel,
    n = id && get(id);
  if (!n && !id?.startsWith("q:")) {
    el.hidden = true;
    return;
  }
  if (id.startsWith("q:")) return;
  const kids = [
      h("h3", chip(iconOf(n), kindOf(n), 34), h("span", n.kind === "function" ? short(n) : n.name)),
      btn("✕", () => unselect(), { class: "close", "aria-label": "Close" }),
    ],
    row = h(
      "div.row",
      btn(n.id === "L:inside" ? "Go inside" : "Open", () => open(id), { class: "main" }),
    );
  if (n.kind === "machine") {
    const s =
      drawn() === "loop"
        ? (JS.find((q, k) => q.machine === n.m.id && k === S.k) ?? JS.find((q) => q.machine === n.m.id))
        : drawn() === "plant" && S.on[0] && S.on[0] !== "request"
          ? null
          : stepAt(n.m.id);
    kids.push(p(h("small", `${n.cls ? `${n.cls.split(",")[0]}, ` : ""}${deptOf(id).name}`)), s ? gdp(s) : p(n.says));
    row.append(btn("Who talks to it?", () => neighbours(id)));
  } else if (n.kind === "scenario") kids.push(p(tag(n.state)), p(n.says), row.children.length ? "" : "");
  else if (n.kind === "wire") {
    const c = callsOf(id);
    kids.push(
      p(
        h(
          "small",
          c.length ? `Used ${c.length} time${c.length > 1 ? "s" : ""} by this request` : "Not used by this request",
        ),
      ),
      h(
        "ul.did",
        ...[...new Set([...c.map((x) => x.fn.split(".").pop()), ...n.w.calls.map((x) => x.fn.split(".").pop())])]
          .slice(0, 5)
          .map((x) => h("li", { class: c.some((q) => q.fn.split(".").pop() === x) ? null : "off" }, h("code", x))),
      ),
      c[0]
        ? h(
            "div.gdp",
            h("div", h("h4", "Got"), p(args(c[0]))),
            h("div", h("h4", "Gave back"), p(c[0].raised ? c[0].raised.type : brief(c[0].result))),
          )
        : "",
    );
    const other = n.w.from === S.who?.slice(2) ? n.w.to : n.w.from;
    row.append(
      btn(`Walk on to ${the(`x:${other}`)}`, () => {
        S.who = `x:${other}`;
        S.sel = null;
        sync();
      }),
    );
  } else if (n.kind === "block") {
    const c = callsOf(id);
    kids.push(
      p(
        h("small", BLOCK[n.b.k][1]),
        ran(id) ? h("small", ". It ran in this request.") : h("small", ". It didn't run in this request."),
      ),
      p(h("code", cutTo(n.b.t, 160))),
      c[0]
        ? h(
            "div.gdp",
            h("div", h("h4", "Got"), p(args(c[0]))),
            h("div", h("h4", "Gave back"), p(c[0].raised ? c[0].raised.type : brief(c[0].result))),
          )
        : "",
    );
  } else if (n.kind === "function") {
    const c = callsOf(id);
    kids.push(
      p(n.says ?? ""),
      c[0]
        ? h(
            "div.gdp",
            h("div", h("h4", "Got"), p(args(c[0]))),
            h("div", h("h4", "Gave back"), p(c[0].raised ? c[0].raised.type : brief(c[0].result))),
            c.length > 1 ? p(h("small", `${c.length} times in this request`)) : "",
          )
        : p(h("small", "Not used by this request.")),
    );
  } else
    kids.push(
      p(
        h("small", KINDS[n.kind][1]),
        n.state && n.kind !== "folder" ? " " : "",
        n.state && n.kind !== "folder" ? tag(n.state) : "",
      ),
      p(cutTo(n.says ?? "", 220)),
    );
  el.replaceChildren(...kids, row);
  el.hidden = false;
  const q = near.get(S.selKey) ?? near.get(id) ?? [st.W / 2, st.H / 2, 0, 0, 0, 0],
    w = 330,
    hh = Math.min(st.H - 24, el.offsetHeight || 300),
    right = q[0] + Math.max(60, q[4] / 2) + 16 + w < st.W;
  el.style.left = `${Math.max(12, right ? q[0] + Math.max(60, q[4] / 2) + 16 : q[0] - Math.max(60, q[4] / 2) - 16 - w)}px`;
  el.style.top = `${Math.max(12, Math.min(st.H - hh - 12, q[1] - hh / 2))}px`;
}
// one of the two sheets of paper beside a machine: before, or after
function side(which) {
  const s = R.steps[S.i],
    c = s[which],
    el = $("card"),
    o = which === "got" ? s.gives : s.got;
  S.sel = `q:${which}`;
  S.selKey = S.sel;
  const con = {
    say: "homie.request/1",
    check: which === "got" ? "homie.request/1" : "homie.request/1",
    fit: "homie.answer/1",
    sentence: which === "gives" ? "homie.answer/1" : null,
    send: "homie.answer/1",
    receive: "homie.request/1",
  }[s.id];
  el.replaceChildren(
    h("h3", chip("envelope", "people", 34), which === "got" ? "What it got" : "What it passes on"),
    btn("✕", () => unselect(), { class: "close", "aria-label": "Close" }),
    p(cap(c.what)),
    rows(c, 8),
    h("details", h("summary", "The whole value"), h("pre", JSON.stringify(c.full, null, 1))),
    h(
      "div.row",
      btn(
        which === "got" ? "Turn to what it became" : "Turn to what it was",
        () => side(which === "got" ? "gives" : "got"),
        { class: "main" },
      ),
      con ? btn("Its contract", () => open(`k:${con}`)) : "",
    ),
  );
  void o;
  el.hidden = false;
  const q = near.get(`q:${which}`) ?? [st.W / 2, st.H / 2];
  el.style.left = `${Math.max(12, Math.min(st.W - 342, q[0] - 165))}px`;
  el.style.top = "12px";
  paintSpots();
}

// ---- lists that stay folded until they're asked for
function tray(kind) {
  const el = $("tray"),
    shut = () => {
      el.hidden = true;
      $("acts").hidden = false;
    },
    top = (t) => [h("h3", { tabindex: "-1" }, t), btn("Close", shut, { class: "close" })],
    item = (label, sub, f, on, extra) =>
      h(
        "li",
        h(
          "button",
          { type: "button", onclick: f, "aria-pressed": String(!!on) },
          extra?.lead ?? "",
          h("span", label, sub ? h("small", sub) : ""),
          extra?.tag ?? "",
        ),
      );
  let kids = [];
  el.classList.remove("wide");
  if (kind === "scenes")
    kids = [
      ...top("What happens in this home"),
      ...["works", "part", "design", "open"].map((s) =>
        h(
          "ul.choose",
          ...SCENARIOS.filter((x) => x.state === s).map((x) =>
            item(
              x.title,
              null,
              () => {
                shut();
                S.sc = x.id;
                S.t = 0;
                S.play = !calm.matches;
                S.sel = null;
                sync();
              },
              x.id === S.sc,
              { lead: chip(x.icon, "people", 30), tag: tag(s) },
            ),
          ),
        ),
      ),
    ];
  if (kind === "flows")
    kids = [
      ...top("How it all works"),
      p(h("small", "Each is a way through the plant. Switch on more than one to lay them over each other.")),
      h(
        "ul.choose",
        ...W.flows.map((f) =>
          item(
            f.name,
            f.what,
            () => {
              if (S.on.includes(f.id) && S.on.length > 1) S.on = S.on.filter((x) => x !== f.id);
              else if (!S.on.includes(f.id)) S.on = [...S.on, f.id];
              S.flow = S.on.includes(f.id) ? f.id : S.on.at(-1);
              S.e = 0;
              A.u = 0;
              sync();
              tray("flows");
            },
            S.on.includes(f.id),
          ),
        ),
      ),
    ];
  if (kind === "ways") {
    const here = routesAt(R.steps[S.i].id),
      one = (r) =>
        item(
          r.name,
          r.why,
          () => {
            shut();
            take(r.id);
          },
          r.id === R.id,
          { lead: h(`i.dot.${r.verdict}`), tag: h(`span.tag.${r.verdict}`, VERDICT[r.verdict]) },
        );
    kids = [
      ...top("What if it goes another way?"),
      R.id !== "good"
        ? h(
            "ul.choose",
            item("All goes well", null, () => {
              shut();
              take("good");
            }),
          )
        : "",
      here.length ? h("ul.choose", ...here.map(one)) : p("Nothing else can happen at this step."),
      h(
        "details",
        { open: !here.length || null },
        h("summary", `All ${ROUTES.length} ways`),
        h("ul.choose", ...ROUTES.filter((r) => !here.includes(r)).map(one)),
      ),
      R.id !== "good" ? compare() : "",
    ];
  }
  if (kind === "jobs")
    kids = [
      ...top("Other recorded jobs"),
      h(
        "ul.choose",
        ...W.loops.map((j) =>
          item(
            j.title,
            null,
            () => {
              shut();
              job(j.id);
              S.k = 0;
              A.go = 1;
              S.sel = null;
              sync({ fresh: true });
            },
            j.id === S.loop,
          ),
        ),
      ),
      h("h4", "The four ways out of the loop"),
      h(
        "ul.choose",
        ...EXITS.map(([a, b, r]) =>
          item(a, b, () => {
            shut();
            job(r);
            S.k = JS.length - 2;
            sync({ fresh: true });
          }),
        ),
      ),
    ];
  if (kind === "time") {
    el.classList.add("wide");
    kids = [
      ...top("The life of this message, call by call"),
      p(h("small", "Each column is a machine, time runs down. Press a call to open it.")),
      timeline(),
    ];
  }
  el.replaceChildren(...kids.filter(Boolean));
  el.hidden = false;
  $("acts").hidden = true;
  el.querySelector("h3").focus({ preventScroll: true });
}
const compare = () => {
  const G = build("good", runs);
  return h(
    "details",
    h("summary", "Lay it over the good way"),
    h(
      "table",
      h("thead", h("tr", h("th", "All goes well"), h("th", R.name))),
      h(
        "tbody",
        ...Array.from({ length: Math.max(G.steps.length, R.steps.length) }, (_, i) => {
          const a = G.steps[i],
            b = R.steps[i];
          return h(
            "tr",
            h("td", a?.title ?? ""),
            h("td", b ? (a?.title === b.title ? "The same" : b.title) : "Not reached"),
          );
        }),
      ),
    ),
  );
};
function timeline() {
  const all = callList(),
    by = new Map(all.map((c) => [c.n, c])),
    E = all
      .map((c) => [fileOwner(by.get(c.parent)?.at.split(":")[0]) ?? "receptionist", fileOwner(c.at.split(":")[0]), c])
      .filter(([a, b]) => a && b && a !== b),
    cols = W.plant.machines.map((m) => m.id).filter((m) => E.some((e) => e[0] === m || e[1] === m));
  return h(
    "div.seq",
    { tabindex: "0" },
    h(
      "table",
      h("thead", h("tr", ...cols.map((m) => h("th", { scope: "col" }, get(`x:${m}`).name)))),
      h(
        "tbody",
        ...E.map(([a, b, c]) => {
          const i = cols.indexOf(a),
            j = cols.indexOf(b),
            l = Math.min(i, j),
            r = Math.max(i, j),
            t = c.fn.split(".").pop();
          return h(
            "tr",
            ...cols.slice(0, l).map(() => h("td")),
            h(
              `td.arrow${j < i ? ".left" : ""}`,
              { colspan: String(r - l + 1) },
              h(
                "button",
                {
                  type: "button",
                  title: `${get(`x:${a}`).name} asks ${low(get(`x:${b}`).name)}: ${c.fn}`,
                  onclick: () => {
                    $("acts").hidden = false;
                    open(idOf(c));
                  },
                },
                j < i ? `← ${t}` : `${t} →`,
              ),
            ),
            ...cols.slice(r + 1).map(() => h("td")),
          );
        }),
      ),
    ),
  );
}

// ---- the sheet
let secList = [];
const wideSheet = () => $("sheet").classList.contains("wide");
function sheetView(fresh) {
  const el = $("sheet"),
    id = node(),
    n = id && get(id);
  $("app").classList.toggle("opened", !!n);
  if (!n) {
    el.hidden = true;
    el.replaceChildren();
    return;
  }
  if (!fresh && el.dataset.id === id && !el.hidden) return;
  el.hidden = false;
  el.dataset.id = id;
  secList = sections(id, ctx);
  const top = h(
    "div.top",
    chip(iconOf(n), kindOf(n), 40),
    h("div", h("h2", { tabindex: "-1" }, n.kind === "function" ? short(n) : n.name), h("small", KINDS[n.kind][1])),
    btn(
      "Wider",
      (e) => {
        el.classList.toggle("wide");
        e.target.textContent = wideSheet() ? "Narrower" : "Wider";
        fit();
      },
      { id: "w-sheet" },
    ),
    btn("Close", back),
  );
  el.replaceChildren(
    top,
    ...secList.map((s, i) =>
      h(
        `div.sec${s.build ? "" : ".none"}`,
        { "data-sec": s.name },
        h(
          "h3",
          h(
            "button",
            { type: "button", "aria-expanded": "false", "aria-controls": `sec-${i}`, onclick: () => section(s.name) },
            s.name,
            h("span.n", s.build ? (s.count ? String(s.count) : "") : "None"),
          ),
        ),
        h("div.in", { id: `sec-${i}`, hidden: true }),
      ),
    ),
  );
  el.scrollTop = 0;
  for (const s of S.secs) section(s, true, true);
}
export function section(name, on, keepList) {
  const i = secList.findIndex((s) => s.name === name);
  if (i < 0) return;
  const s = secList[i],
    box = $(`sec-${i}`),
    b = box.previousSibling.firstChild,
    open1 = on ?? box.hidden;
  if (open1 && !box.firstChild) {
    try {
      box.replaceChildren(s.build ? s.build() : p(s.why));
    } catch (e) {
      console.error(e);
      box.replaceChildren(p("This part could not be shown."));
    }
  }
  box.hidden = !open1;
  b.setAttribute("aria-expanded", String(open1));
  if (!keepList) {
    S.secs = S.secs.filter((x) => x !== name);
    if (open1) {
      S.secs.push(name);
      while (S.secs.length > 2) section(S.secs[0], false);
      box.parentNode.scrollIntoView?.({ block: "nearest" });
    }
  }
}
// ---- the tree at the side
function treeView() {
  const P = new Set(path(A.here ?? "root")),
    row = (id, deep) => {
      const n = get(id),
        on = P.has(id),
        kids = on
          ? id === "root"
            ? ["L:real", "L:touch", "L:inside", ...W.plant.depts.map((d) => `D:${d.id}`), "gaps"]
            : picture(id).slice(0, 40)
          : [];
      return h(
        "li",
        h(
          "button",
          {
            type: "button",
            class: on ? "on" : null,
            "aria-current": id === A.here ? "true" : null,
            "data-go": id,
            onclick: () => open(id),
          },
          cutTo(n.name, 48),
          n.kind === "dept" && !on
            ? ""
            : n.kind === "dept"
              ? h("small", n.says)
              : n.kind === "machine" && n.cls
                ? h("small", n.cls.split(",")[0])
                : "",
        ),
        kids.length && deep < 12 ? h("ul", ...kids.map((k) => row(k, deep + 1))) : "",
      );
    };
  const el = $("tree");
  el.replaceChildren(h("ul", row("root", 0)));
  el.querySelector("[aria-current]")?.scrollIntoView?.({ block: "nearest" });
}
// ---- search and about
function closeAll() {
  $("find").hidden = $("about").hidden = $("bench").hidden = true;
  $("app").inert = false;
}
function finder() {
  const inp = h("input", {
      type: "search",
      placeholder: "A machine, class, file, rule, setting or gap",
      "aria-label": "Search homie",
    }),
    out = h("div"),
    show = () => {
      const L = find(inp.value);
      out.replaceChildren(
        inp.value.trim().length < 2
          ? p(h("small", "Type two letters or more."))
          : L.length
            ? h(
                "ul.choose",
                ...L.map((id) => {
                  const n = get(id);
                  return h(
                    "li",
                    h(
                      "button",
                      { type: "button", "data-go": id, onclick: () => open(id) },
                      chip(iconOf(n), kindOf(n), 30),
                      h(
                        "span",
                        n.kind === "function" ? short(n) : n.name,
                        h("small", `${KINDS[n.kind][1]}${deptOf(id) ? `, ${deptOf(id).name}` : ""}`),
                      ),
                    ),
                  );
                }),
              )
            : p("Nothing in homie has that name."),
      );
    };
  inp.oninput = show;
  show();
  $("find").replaceChildren(h("div", inp, out, btn("Close", closeAll, { class: "close" })));
  $("find").hidden = false;
  $("app").inert = true;
  inp.focus();
}
function about() {
  $("about").replaceChildren(
    h(
      "div",
      h("h2", "About"),
      btn("Close", closeAll, { class: "close" }),
      p(
        `This is the homie in your folder “${ABOUT.root}”: branch ${ABOUT.branch}, commit `,
        h("a", { href: `${REPO}/tree/${ABOUT.commit}`, target: "_blank", rel: "noopener" }, ABOUT.commit.slice(0, 7)),
        ABOUT.changed.length
          ? `, with ${ABOUT.changed.length} changed file${ABOUT.changed.length === 1 ? "" : "s"}, listed below.`
          : ". No file differs from that commit.",
      ),
      ABOUT.changed.length ? h("ul.plain", ...ABOUT.changed.map((file) => h("li", h("code", file)))) : "",
      p(
        "Recorded runs use typed requests, simulated patches and a test store. The house illustrates the experience. Hardware, speech and planned scenarios are visual examples. Inside uses recorded traces and explanatory diagrams.",
      ),
      h("h3", "What the colours mean"),
      h(
        "ul.legend",
        ...Object.values(KIND).map(([, , t], i) =>
          h("li", chip(["mic", "gear", "socket", "tools", "database", "phone"][i], Object.keys(KIND)[i], 30), t),
        ),
        h("li", h("i.dot.ok"), "Works, or handled"),
        h("li", h("i.dot.part"), "Partly"),
        h("li", h("i.dot.bad"), "Goes wrong"),
        h("li", h("i.dot.plan"), "Designed, not built"),
      ),
      h("h3", "What isn't real here"),
      h(
        "ul",
        ...[
          "In the runs a practice store stands in for the encrypted database.",
          "A written script plays the AI in the job loop. No model was asked.",
          "The shop is a pretend one from homie's own tests.",
          "The patches have no program yet. Their code sketches are ours and were never compiled.",
          "Speech isn't built. In the runs the words were typed.",
        ].map((x) => h("li", x)),
      ),
      h("h3", "Keys"),
      h(
        "dl.rows",
        ...[
          ["Left, right", "one step back or on"],
          ["Space", "play or pause"],
          ["Enter", "open what is selected"],
          ["Esc", "one step out"],
          ["/", "search"],
          ["1, 2, 3", "the three layers"],
        ].map(([a, b]) => h("div", h("dt", a), h("dd", b))),
      ),
      h("p.soft", "Drawn with three.js (MIT licence). Typefaces: Anek and Fira Code (SIL Open Font License)."),
    ),
  );
  $("about").hidden = false;
  $("app").inert = true;
  $("about").querySelector("h2").setAttribute("tabindex", "-1");
  $("about").querySelector("h2").focus();
}
function hint(t) {
  const el = $("hint");
  if (!t) {
    if (!el.hidden) {
      el.hidden = true;
      keep.set("hint", "1");
    }
    return;
  }
  if (keep.get("hint")) return;
  el.textContent = t;
  el.hidden = false;
}

// ---- drawing
export function sync({ push = false, fresh = false } = {}) {
  if (!A.ready) return;
  S.e = Math.min(S.e, flowNow().edges.length - 1);
  sheetView(fresh);
  if (fresh) fit(true);
  const d = drawn();
  if (d === "device") V.device.open(S.tp, POINTS[S.tp].parts);
  if (d === "plant") for (const f of W.flows) if (S.on.includes(f.id)) V.plant.way(f);
  if (d === "inner" && (fresh || shown.id !== node())) openInner(node());
  if (d === "real" && node()) S.fw = null;
  if (S.who || S.sel?.startsWith("e:")) wireSpots();
  else wireBox();
  words();
  crumbs();
  acts();
  drive();
  try {
    const a = address();
    if (push) history.pushState(snap(), "", a);
    else history.replaceState(history.state?.layer ? snap() : null, "", a);
  } catch {
    useHistory = false;
  }
  paint();
  card();
  $("view").setAttribute("aria-label", $("say").textContent);
  wake();
}
const mostly = (id) => {
  const by = {};
  for (const c of callsOf(id)) {
    const f = c.fn.split(".").pop();
    by[f] = (by[f] ?? 0) + 1;
  }
  return Object.entries(by).sort((a, b) => b[1] - a[1])[0][0];
};
let wireEls = [];
const wireBox = () => {
  for (const e of wireEls) e.remove();
  wireEls = [];
};
function wireSpots() {
  wireBox();
  const m = S.who?.slice(2);
  if (!m) return;
  wireEls = Object.entries(W.wires)
    .filter(([, w]) => w.from === m || w.to === m)
    .map(([id, w]) => {
      const c = callsOf(id).length,
        e = h(
          "button.spot",
          {
            type: "button",
            "data-go": id,
            "aria-label": get(id).name,
            onclick: () => (S.sel === id ? open(id) : ((S.sel = id), (S.selKey = null), sync())),
          },
          h(
            "span.tip",
            c ? mostly(id) : w.calls[0].fn.split(".").pop(),
            h("small", c ? `${c} call${c > 1 ? "s" : ""}` : "not used here"),
          ),
        );
      e.w = w;
      e.used = c;
      if (S.sel === id) e.classList.add("sel");
      $("spots").append(e);
      return e;
    });
  const top = [...wireEls].sort((a, b) => b.used - a.used).slice(0, 4);
  for (const e of top) if (e.used) e.classList.add("name");
}
function paint() {
  const d = drawn(),
    t = A.time;
  if (d === "real") {
    const s = scene(),
      acts1 = s.acts.map((a) => ({ ...a, t: clamp((S.t - a.from) / a.long, 0, 1.0) })),
      where = {};
    for (const [k, v] of Object.entries(HOMEBASE)) where[k] = { at: v };
    for (const a of s.acts) if (a.who && a.at in PATCH) where[a.who] = { at: a.at };
    if (s.acts.some((a) => a.at === "phone")) where.asha = { at: "phone" };
    if (s.walk) {
      const a = s.acts[0],
        k = clamp((S.t - a.from - a.long * 0.35) / (a.long * 0.45));
      if (k > 0) where[a.who] = { at: a.at, to: "hall", k: ease(k) };
    }
    V.home.frame(acts1, { where, focus: null, dive: 0 });
  } else if (d === "touch") V.touch.frame(S.tp, Math.max(0.5, t % 100));
  else if (d === "device") V.device.frame(S.fw ?? "press", calm.matches ? 9 : A.u);
  else if (d === "plant") {
    const nd = nearDept();
    if (nd) A.nearWas = nd;
    V.plant.frame({
      on: nd || S.who ? [] : S.on,
      now: now() ? { f: flowNow(), k: S.e } : null,
      u: clamp(A.u / 1.3),
      near: nd ?? (A.close > 0 ? A.nearWas : null),
      zoom: A.close,
      lit: S.who ? linked() : null,
    });
  } else if (d === "line")
    V.line.frame(S.i, A.u, {
      from: A.go < 1 ? A.from : S.i,
      go: A.go,
      zoom: A.zoom,
      done: S.i === R.steps.length - 1 && A.u >= LENGTH && A.zoom === 1,
    });
  else if (d === "loop") {
    const s = JS[Math.min(S.k, JS.length - 1)];
    V.loop.frame({
      from: A.go < 1 ? (A.was ?? s.at) : s.at,
      to: s.at,
      go: A.go,
      t: A.u,
      round: s.round,
      max: J.max_rounds ?? 6,
    });
  } else V.inner.frame(A.apart, t, { now: shown.items.indexOf(stops()[S.at]) });
  paintSpots();
  for (const e of wireEls) {
    const m = e.w.mid;
    if (!m) {
      e.hidden = true;
      continue;
    }
    e.hidden = false;
    e.style.transform = `translate(${Math.round(m[0] - (e.offsetWidth || 44) / 2)}px, ${Math.round(m[1] - (e.offsetHeight || 44) / 2)}px)`;
  }
}
let awake = false,
  last = 0;
const wake = () => {
  if (!awake && A.ready) {
    awake = true;
    last = 0;
    requestAnimationFrame(frame);
  }
};
function frame(n) {
  if (!A.ready) {
    awake = false;
    return;
  }
  const dt = last ? Math.min(0.1, (n - last) / 1000) : 0.016;
  last = n;
  A.time += dt;
  let more = false;
  const d = drawn(),
    step = (k, goal, s) => {
      if (A[k] === goal) return;
      A[k] = calm.matches ? goal : A[k] < goal ? Math.min(goal, A[k] + dt / s) : Math.max(goal, A[k] - dt / s);
      more = true;
    };
  if (d === "inner") step("apart", 1, 0.55);
  step("close", nearDept() ? 1 : 0, 0.7);
  if (d === "line") step("zoom", S.wideView ? 1 : 0, 0.8);
  if (d === "line" || d === "loop") {
    if (A.go < 1) {
      A.go = Math.min(1, A.go + dt / (d === "loop" ? 1.1 : 0.8));
      more = true;
    } else if (A.u < LENGTH) {
      A.u = Math.min(LENGTH, A.u + dt);
      more = true;
    }
  } else if (d === "device" ? A.u < 6 : d === "plant" ? A.u < 1.6 : d === "touch" && A.u < 0.6) {
    A.u += dt;
    more = true;
  }
  if (S.play) {
    more = true;
    if (d === "real") {
      S.t = Math.min(lasts(scene()), S.t + dt);
      drive2();
      if (S.t >= lasts(scene())) {
        S.play = false;
        drive();
      }
    } else {
      A.rest = (A.rest ?? 0) + dt;
      const wait =
        d === "line"
          ? LENGTH + 1.4
          : d === "loop"
            ? 4.2
            : d === "device"
              ? 4
              : d === "plant"
                ? 2.4
                : d === "inner"
                  ? 2.6
                  : 3;
      if (A.rest > wait && A.go >= 1) {
        const [N1, k] = LEN();
        A.rest = 0;
        if (k < N1 - 1) {
          go(k + 1);
          S.play = true;
        } else {
          S.play = false;
        }
        drive();
      }
    }
  }
  if (S.who && S.sel?.startsWith("e:") && !calm.matches) more = true;
  paint();
  if (more) requestAnimationFrame(frame);
  else awake = false;
}
const drive2 = () => {
  $("track").value = LEN()[1];
};
function fit(quiet) {
  const b = $("stage").getBoundingClientRect();
  if (!st || !b.width) return;
  const w = Math.round(b.width),
    hh = Math.round(b.height);
  if (w === st.W && hh === st.H) return;
  st.size(w, hh, globalThis.devicePixelRatio || 1);
  for (const e of made.values()) e.size = null;
  if (!quiet && A.ready) {
    if (drawn() === "inner") openInner(node());
    paint();
    card();
    wake();
  } else if (drawn() === "inner") openInner(node());
}

// ---- hands
$("next").onclick = next;
$("back").onclick = prev;
$("play").onclick = () => playing(!S.play);
$("track").oninput = (e) => {
  S.play = false;
  go(+e.target.value);
};
for (const b of $("layers").children) b.onclick = () => layer(b.dataset.layer);
$("t-find").onclick = finder;
$("t-about").onclick = about;
// ---- the homie in this folder, run from here
const runner = bench($("bench"), {
  close: closeAll,
  open: (id) => open(id),
  homes: ABOUT.homes,
  places: ABOUT.places,
  follow: (run) => {
    runs.typed = run;
    closeAll();
    keepPlace();
    S.layer = "inside";
    S.open = [];
    S.who = null;
    take("typed");
  },
});
$("t-bench").onclick = () => {
  S.play = false;
  $("bench").hidden = false;
  $("app").inert = true;
  runner("try");
};
$("t-from").onclick = about;
$("t-from").textContent =
  `${ABOUT.commit.slice(0, 7)}${ABOUT.changed.length ? ` · ${ABOUT.changed.length} changed` : ""}`;
$("t-from").title = ABOUT.branch + " · " + $("t-from").textContent;
$("t-tree").onclick = () => {
  const e = $("tree");
  e.hidden = !e.hidden;
  $("t-tree").setAttribute("aria-expanded", String(!e.hidden));
  if (!e.hidden) treeView();
  fit();
};
$("view").onclick = () => {
  if (S.sel) unselect();
  hint(null);
};
for (const id of ["find", "about", "bench"])
  $(id).onclick = (e) => {
    if (e.target === $(id)) closeAll();
  };
globalThis.addEventListener("keydown", (e) => {
  if (!A.ready || e.ctrlKey || e.metaKey || e.altKey) return;
  const inBox = /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName ?? "") && e.target.id !== "track",
    over = ["find", "about", "bench"].some((id) => !$(id).hidden);
  if (e.key === "Escape") {
    if (over) return closeAll();
    if (!$("tray").hidden) {
      $("tray").hidden = true;
      $("acts").hidden = false;
      return;
    }
    if (S.sel) return unselect();
    if (S.who) {
      S.who = null;
      return back2();
    }
    return back();
  }
  if (over || inBox) return;
  const onBtn = /^(BUTTON|A|SUMMARY)$/.test(e.target.tagName ?? "");
  if (e.key === "/") {
    e.preventDefault();
    finder();
  } else if (e.key === "ArrowRight" && e.target.id !== "track") {
    e.preventDefault();
    next();
  } else if (e.key === "ArrowLeft" && e.target.id !== "track") {
    e.preventDefault();
    prev();
  } else if (e.key === " " && !onBtn) {
    e.preventDefault();
    playing(!S.play);
  } else if (e.key === "Enter" && !onBtn && S.sel && get(S.sel)) open(S.sel);
  else if ("123".includes(e.key) && e.key) layer(["real", "touch", "inside"][+e.key - 1]);
});
export {
  A,
  press,
  spots,
  neighbours,
  drawn,
  tray,
  finder,
  ctx,
  W,
  get,
  path,
  insideOf,
  sections as sheetOf,
  V as scenes,
};
export const ready = (async () => {
  const hash = location.hash.slice(1);
  const [, list, hm, jobs] = await Promise.all([
    world(),
    load("routes"),
    load("home"),
    load("jobs"),
    document.fonts?.load?.('600 20px "Anek Devanagari"').catch(() => {}),
  ]);
  runs = Object.fromEntries(list.map((r) => [r.id, r]));
  engineRuns = jobs;
  // Match simultaneous actions by patch, never by completion order.
  const recordings = { add: "one", two: "two-at-once", which: "each-list", undo: "undo-elsewhere", lang: "languages", both: "both-hear" };
  for (const scene of SCENARIOS) {
    if (scene.state === "design") scene.acts.forEach((action) => (action.plan = true));
    if (scene.id === "steps" || scene.id === "tools") {
      const run = jobs.find((job) => job.id === (scene.id === "steps" ? "engine-two" : "shop-ask"));
      const first = scene.acts[0];
      first.says = run.input.says;
      first.answer = run.result.sent[0].spoken;
      if (scene.id === "tools") {
        const approved = jobs.find((job) => job.id === "shop-yes");
        scene.acts.at(-1).answer = approved.result.sent[0].spoken;
      }
    }
    if (!recordings[scene.id]) continue;
    const rows = [...hm.acts[recordings[scene.id]].said];
    for (const action of scene.acts) {
      const index = rows.findIndex((row) => row.at === action.at && row.says === action.says);
      if (index < 0) throw new Error("Recording mismatch for " + scene.title);
      const { answer } = rows.splice(index, 1)[0];
      action.answer = answer.spoken;
      action.signal = answer.signal;
      action.shown = answer.lines.length ? answer.lines.join(", ") : answer.shown;
    }
    if (rows.length) throw new Error("Incomplete scene for " + scene.title);
    scene.recorded = true;
  }
  home = { ...hm, runs: Object.fromEntries(Object.entries(hm.traces).map(([k, v]) => [`good-${k}`, v])) };
  try {
    st = new Stage($("view"));
  } catch (e) {
    console.error(e);
    $("loading").textContent = "This picture needs WebGL, which this browser has switched off.";
    return;
  }
  SM = st;
  void SM;
  for (const [k, make] of Object.entries({
    home: () => new Home(st),
    touch: () => new Touch(st),
    device: () => new Device(st),
    line: () => {
      const L = new Line(st);
      L.show(R.steps);
      return L;
    },
    plant: () => new Yard(st, W.plant),
    loop: () => new Ring(st),
    inner: () => new Inner(st),
  }))
    Object.defineProperty(V, k, { get: () => (built[k] ??= make()) });
  choose("good");
  job("engine-two");
  if (hash) parse(hash);
  A.ready = true;
  A.zoom = S.wideView ? 1 : 0;
  fit(true);
  new ResizeObserver(() => fit()).observe($("stage"));
  S.play = false;
  sync({ fresh: true });
  $("cover").hidden = true;
  hint("Select a point for details. Select it again to explore.");
})();
ready.catch((error) => {
  console.error(error);
  $("loading").textContent = "Walkthrough data is incomplete. Rebuild with docs/walkthrough/open and reload.";
});
