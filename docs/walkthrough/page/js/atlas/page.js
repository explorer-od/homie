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
  the,
  noOf,
  STATE,
} from "./nodes.js";
import { WHY, TRAVELS } from "../data.js";
import { bar, number, named } from "./where.js";
import { TOUR, seen, start, map } from "./guide.js";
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
  tour: null,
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
  fileOwner = (f) => W.plant.own[f] ?? (/storage|sqlcipher/.test(f) ? "store" : null);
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
    looping() && ["x:jobs", "x:gate", "x:budget"].includes(id)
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
        sub: "Go inside",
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
      if (k !== "patch") {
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
          name: (!small && !S.who) || (e && [get(`x:${e[0]}`)?.dept, get(`x:${e[1]}`)?.dept].includes(q.id)),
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
        sub: nd ? (m.planned ? `${cap(m.means)}. Not built yet` : cap(m.means)) : "",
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
          label: id === "send" ? "Web server, again" : get(`x:${MACHINE_OF[id]}`).name,
          sub: used.has(id) ? `Step ${R.steps.findIndex((x) => x.id === id) + 1}` : "Not on this route",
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
        label: `Go inside ${the(`x:${MACHINE_OF[s.id]}`)}`,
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
      const m = { settle: "budget", phone: "desk" }[id] ?? id,
        me = (s.at === "gone" ? "settle" : s.at) === id;
      out.push({
        id: `x:${m}`,
        key: `r-${id}`,
        pos: q,
        label: { settle: "Budget, again", phone: "Approving phone" }[id] ?? get(`x:${m}`).name,
        name: me || (!small && ["engine", "planner", "answers"].includes(id)),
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
        label: "A known phrase skips this loop",
        sub: "No AI model is asked",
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
        label: cutTo(n.name, n.kind === "block" ? 54 : 34),
        sub:
          n.kind === "block"
            ? BLOCK[n.b.k][1]
            : ["function", "machine", "class"].includes(n.kind) && n.says
              ? cutTo(n.says.split(/\. /)[0], 46)
              : KINDS[n.kind][1],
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
// A part shows its own number, a step of the route its place in the route.
const numbered = (s) => (s.big || s.cls === "say" || s.cls === "answer" ? [] : [number(s.id)].filter(Boolean));
const made = new Map();
let spotList = [];
// Names that would lie over each other move apart, up or down, by as little as it takes.
function apart(list, taken = []) {
  for (const one of list) {
    const hits = (y) =>
      taken.find((q) => one.x < q.x + q.w && q.x < one.x + one.w && y < q.y + q.h && q.y < y + one.h) ?? null;
    let best = one.y;
    if (hits(best)) {
      const tries = taken
        .filter((q) => one.x < q.x + q.w && q.x < one.x + one.w)
        .flatMap((q) => [q.y + q.h + 3, q.y - one.h - 3])
        .filter((y) => y > 2 && y + one.h < st.H - 2 && Math.abs(y - one.y) < 160 && !hits(y))
        .sort((a, b) => Math.abs(a - one.y) - Math.abs(b - one.y));
      best = tries[0] ?? best;
    }
    one.y = best;
    taken.push(one);
  }
  return taken;
}
const over = (id) => {
  const e = $(id);
  return e.hidden || !e.offsetWidth
    ? []
    : [{ x: e.offsetLeft - 4, y: e.offsetTop, w: e.offsetWidth + 8, h: e.offsetHeight }];
};
let taken = [];
function paintSpots() {
  const L = spots(),
    flat = [],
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
      e.tip.replaceChildren(...numbered(s), s.label ?? "", s.sub ? h("small", s.sub) : "");
      const pin = s.pin
        ? h(`span.pin${s.dash ? ".part" : ""}`, { style: `--c:${s.c}` }, icon(s.pin, 18), s.mark ? h("i", s.mark) : "")
        : "";
      e.el.replaceChildren(pin, e.tip);
      e.el.setAttribute("aria-label", `${noOf(s.id)} ${s.label}${s.sub ? `. ${s.sub}` : ""}`.trim());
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
    e.el.hidden = !ok || y < -30 || y > st.H + 20;
    near.set(key, [x, y, X, Y, w, hh]);
    if (!near.has(s.id)) near.set(s.id, near.get(key));
    if (!s.big && !e.el.hidden && (s.name || sel))
      flat.push({ x: X, y: Y, w, h: hh, e: e.el, first: sel ? 0 : s.now ? 1 : s.cls === "dept" ? 3 : 2 });
    else e.el.style.transform = `translate(${Math.round(X)}px, ${Math.round(Y)}px)`;
  }
  taken = apart(
    flat.sort((a, b) => a.first - b.first),
    [...over("lead"), ...over("acts")],
  );
  for (const one of flat) one.e.style.transform = `translate(${Math.round(one.x)}px, ${Math.round(one.y)}px)`;
  for (const [k, e] of made)
    if (!seen.has(k)) {
      e.el.remove();
      made.delete(k);
    }
  wires();
}
// ---- which machine calls which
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
// The heads of the arrows, for a used and an unused connection.
const tips = () => {
  const make = (name, more) => {
      const e = document.createElementNS("http://www.w3.org/2000/svg", name);
      for (const [k, v] of Object.entries(more)) e.setAttribute(k, v);
      return e;
    },
    defs = make("defs", {});
  for (const [name, color] of [
    ["on", "#1f4fd8"],
    ["off", "#8893a6"],
  ]) {
    const mark = make("marker", {
      id: `tip-${name}`,
      viewBox: "0 0 10 10",
      refX: 9,
      refY: 5,
      markerWidth: 8,
      markerHeight: 8,
      orient: "auto",
    });
    mark.append(make("path", { d: "M0 0L10 5L0 10z", fill: color }));
    defs.append(mark);
  }
  return defs;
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
    kids = [tips()];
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
    e.setAttribute("marker-end", `url(#tip-${used ? "on" : "off"})`);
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
    // What travels is written nearer to the other machine, where there is room.
    const u = w.from === m ? 0.66 : 0.34;
    w.mid = [
      (1 - u) ** 2 * x1 + 2 * u * (1 - u) * mx + u * u * x2,
      (1 - u) ** 2 * y1 + 2 * u * (1 - u) * my + u * u * y2,
    ];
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
  leave();
  keepPlace();
  const way = up(id) === node() || !node() ? "in" : "out";
  ghost(way, near.get(S.selKey) ?? near.get(id));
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
  ghost("out");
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
const DEPTH = { real: 0, touch: 1, inside: 2 };
export function layer(to) {
  leave();
  if (to !== S.layer || node())
    ghost(DEPTH[to] >= DEPTH[S.layer] && !node() ? "in" : "out", to === "inside" ? near.get("L:inside") : null);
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
  leave();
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
  if (S.tour !== null) return [TOUR.length, S.tour];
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
  if (S.tour !== null) return tourTo(k);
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
  if (S.tour !== null) return k < n - 1 ? go(k + 1) : tourOver();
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
  if (S.tour !== null) return go(k - 1);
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
  if (on && S.tour === null && drawn() === "real" && S.t >= lasts(scene())) S.t = 0;
  else if (on && k >= n - 1 && (S.tour !== null || drawn() !== "real")) (go(0), (S.play = true));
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
    who = [chip(iconOf(m), kindOf(m), 28), number(S.who), m.name];
    say = `What ${the(S.who)} is connected to`;
    more =
      "An arrow points to the machine that is asked. Blue ones were used by this request. Press one to see what travels.";
  } else if (d === "real") {
    const s = scene();
    const source = s.recorded ? "Recorded run" : ["tools", "steps"].includes(s.id) ? "Scripted model" : "Illustration";
    who = [number(`S:${s.id}`), h("span.context", `of ${SCENARIOS.length}`), tag(s.state), h("span.context", source)];
    say = s.title;
    more = s.line;
  } else if (d === "touch") {
    const q = POINTS[S.tp];
    who = [number(`T:${S.tp}`), tag(q.state)];
    say = q.name;
    more = q.now;
  } else if (d === "device") {
    const f = FLOW.find((x) => x.id === S.fw) ?? FLOW[0];
    who = [h("b.step", `Step ${FLOW.indexOf(f) + 1} of ${FLOW.length}`), POINTS[S.tp].name, tag("plan")];
    say = f.title;
    more = WHY.patch[f.id]?.why ?? "";
  } else if (d === "plant") {
    if (n?.kind === "dept") {
      who = [number(o), "Department"];
      say = n.name;
      more = n.says;
    } else if (S.on.length) {
      const f = flowNow(),
        e = f.edges[S.e];
      who = [h("b.step", `Call ${S.e + 1} of ${f.edges.length}`), f.name];
      say =
        e[0] === e[1]
          ? `${cap(the(`x:${e[0]}`))} ${e[5]}.`
          : `${cap(the(`x:${e[0]}`))} ${f.id === "start" ? "starts" : "asks"} ${the(`x:${e[1]}`)}.`;
      more = S.e ? h("span", h("code", e[2]), " ", e[5] || get(e[3])?.says || "") : f.what;
    } else {
      say = "All machines of homie";
      more = "25 machines in 12 departments. Press one to see what it does.";
    }
  } else if (d === "line") {
    const s = R.steps[S.i];
    who = [
      h("b.step", `Step ${S.i + 1} of ${R.steps.length}`),
      number(`x:${MACHINE_OF[s.id]}`),
      h("strong", get(`x:${MACHINE_OF[s.id]}`).name),
      h("span", get(`x:${MACHINE_OF[s.id]}`).means ?? ""),
      s.state === "planned" ? tag("planned") : "",
      R.id !== "good" ? tag(R.verdict === "bad" ? "faulty" : R.verdict) : "",
    ];
    say = s.title;
    more =
      R.id !== "good" && S.i === R.steps.length - 1
        ? `You hear: ${ending(R).hear} ${R.why ?? ""}`
        : R.id !== "good"
          ? `Route: ${R.name}. ${WHY.request[s.id]?.why ?? ""}`
          : S.i === R.steps.length - 1
            ? `You hear: ${ending(R).hear}`
            : (WHY.request[s.id]?.why ?? "");
  } else if (d === "loop") {
    const s = JS[S.k];
    who = [
      h("b.step", `Step ${S.k + 1} of ${JS.length}`),
      number(`x:${s.machine}`),
      h("strong", get(`x:${s.machine}`).name),
      h("span.context", `Scripted model${s.round ? ` · Round ${s.round}` : ""}`),
    ];
    say = s.title;
    more = s.note || (WHY.job[s.at]?.why ?? "");
  } else {
    who = [
      chip(iconOf(n), kindOf(n), 28),
      number(o),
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
            q.kind === "block" ? `${q.says} ` : `${short(q)}. ${q.says ?? ""} `,
            c[0]
              ? h(
                  "span",
                  `Got ${args(c[0])}. Gave ${c[0].raised ? `an error, ${c[0].raised.type}` : brief(c[0].result)}.`,
                )
              : "",
          )
        : (n.says ?? "");
  }
  if (S.tour !== null) {
    who = [h("b.step", `Stop ${S.tour + 1} of ${TOUR.length}`)];
    ({ say, more } = TOUR[S.tour]);
  }
  $("stage").dataset.view = d;
  $("who").replaceChildren(...who.filter(Boolean));
  $("say").textContent = say;
  $("more").replaceChildren(more);
}
// The bar at the top: where this is, and which moment of what.
const here = () =>
  node() ??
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
          : "L:inside");
const placeOf = (id) => {
  const ids = path(id).slice(1);
  return ids[0]?.startsWith("D:") ? ["L:inside", ...ids] : ids.length ? ids : ["L:inside"];
};
const said = () => R.run?.input?.says ?? "Shampoo is over";
const moment = () => {
  if (S.layer === "inside" && S.view === "line")
    return {
      what: `“${said()}”`,
      step: `Step ${S.i + 1} of ${R.steps.length}`,
      steps: R.steps.map((s, k) => ({
        id: `x:${MACHINE_OF[s.id]}`,
        label: [h("b.step", String(k + 1)), s.title],
        on: k === S.i,
        pick: () => (leave(), (S.open = []), sync({ fresh: true }), to(k)),
      })),
    };
  if (S.layer === "inside" && S.view === "loop")
    return {
      what: J.title,
      step: `Step ${S.k + 1} of ${JS.length}`,
      steps: JS.map((s, k) => ({
        id: `x:${s.machine}`,
        label: [h("b.step", String(k + 1)), s.title],
        on: k === S.k,
        pick: () => (leave(), (S.open = []), sync({ fresh: true }), toLoop(k)),
      })),
    };
  if (S.layer === "touch" && S.fw)
    return {
      what: POINTS[S.tp].name,
      step: `Step ${
        Math.max(
          0,
          FLOW.findIndex((f) => f.id === S.fw),
        ) + 1
      } of ${FLOW.length}`,
      steps: FLOW.map((f, k) => ({
        id: `w:${S.tp}.${f.id}`,
        label: [h("b.step", String(k + 1)), f.title],
        on: f.id === S.fw,
        pick: () => (leave(), (S.open = []), sync({ fresh: true }), go(k)),
      })),
    };
  return null;
};
let where = null;
function crumbs() {
  const id = here();
  where ??= bar($("crumbs"), $("menu"), { go: (x) => (x.startsWith("L:") ? layer(x.slice(2)) : open(x)) });
  const ids = placeOf(id);
  where.show(ids, moment());
  A.here = id;
  A.above = ids.at(-2) ?? null;
  $("up").disabled = !A.above && !node();
  $("up").title = A.above ? `To ${get(A.above).name}` : "";
  known.add(id);
  if (node() || S.sel || S.layer === "inside") known.add(machineOf(id));
  known.add(`L:${S.layer}`);
  if (!$("tree").hidden) treeView();
  if (!$("map").hidden) mapView();
}
// One level up: from a part to what it is in, from there to the department, the layer and the house.
function upward() {
  if (!A.above) return node() ? back() : layer("real");
  if (A.above.startsWith("L:")) {
    if (S.layer === "real" || S.layer === "touch") {
      leave();
      if (node() || S.fw) {
        keepPlace();
        ghost("out");
        S.open = [];
        S.fw = null;
        S.sel = null;
        return sync({ push: true, fresh: true });
      }
      return layer("real");
    }
    if (node() || S.view !== "plant" || S.who) {
      leave();
      keepPlace();
      ghost("out");
      Object.assign(S, { open: [], view: "plant", who: null, sel: null });
      return sync({ push: true, fresh: true });
    }
    return layer("real");
  }
  open(A.above);
}
// Leaving a picture: a copy of it grows or shrinks away while the next one comes in, so that it reads as one move.
function ghost(way, at) {
  if (!A.ready || calm.matches || !$("view").animate) return;
  try {
    paint();
    const was = $("view"),
      copy = document.createElement("canvas");
    copy.width = was.width;
    copy.height = was.height;
    copy.getContext("2d").drawImage(was, 0, 0);
    copy.className = "ghost";
    copy.setAttribute("aria-hidden", "true");
    const middle = at ? `${at[0]}px ${at[1]}px` : "50% 50%",
      inward = way === "in",
      time = { duration: 480, easing: "cubic-bezier(.3,0,.2,1)" };
    copy.style.transformOrigin = was.style.transformOrigin = middle;
    was.after(copy);
    copy
      .animate([{ opacity: 1 }, { opacity: 0, transform: `scale(${inward ? 1.9 : 0.6})` }], time)
      .finished.finally(() => copy.remove());
    was.animate([{ transform: `scale(${inward ? 0.72 : 1.35})` }, { transform: "none" }], time);
    $("spots").animate([{ opacity: 0 }, { opacity: 0, offset: 0.55 }, { opacity: 1 }], time);
  } catch {
    // The next picture simply appears.
  }
}
// ---- the guided way
function tourTo(k) {
  const at = TOUR[k].at,
    was = drawn(),
    deep = S.layer;
  const same = was === (at.open ? "inner" : at.layer === "real" ? "real" : at.layer === "touch" ? "device" : at.view);
  if (!same) ghost(at.layer !== deep ? (DEPTH[at.layer] > DEPTH[deep] ? "in" : "out") : at.open ? "in" : "out");
  $("tray").hidden = true;
  $("acts").hidden = false;
  closeAll();
  if (R.id !== "good" || S.run !== "good") choose("good");
  Object.assign(S, {
    tour: k,
    layer: at.layer,
    open: at.open ? [at.open] : [],
    sel: null,
    selKey: null,
    who: null,
    at: 0,
    pg: 0,
  });
  S.secs = ["Overview"];
  if (at.sc) Object.assign(S, { sc: at.sc, t: calm.matches ? at.t : Math.max(0, at.t - 0.5) });
  if (at.tp) Object.assign(S, { tp: at.tp, fw: at.fw });
  if (at.view) S.view = at.view;
  if (at.flow) Object.assign(S, { flow: at.flow, on: [at.flow], e: 0 });
  A.until = at.t ?? null;
  if (at.step) {
    const i = R.steps.findIndex((s) => s.id === at.step),
      on = same && i > S.i && !calm.matches;
    A.from = on ? S.i : i;
    A.go = on ? 0 : 1;
    S.i = i;
    S.wideView = false;
  }
  A.u = calm.matches ? LENGTH : 0;
  A.apart = at.open && !calm.matches ? 0 : 1;
  A.tour = k;
  sync({ fresh: true, push: k === 0 });
}
function tourOver() {
  S.play = false;
  leave();
  A.tour = null;
  startView(true);
}
const leave = () => {
  if (S.tour === null) return;
  S.tour = null;
  S.play = false;
  A.until = null;
};
const known = seen();
function shows(id) {
  $(id).hidden = false;
  $("app").inert = true;
  ($(id).querySelector("h2") ?? $(id).querySelector("input"))?.focus({ preventScroll: true });
}
function startView(over = false) {
  S.play = false;
  drive();
  start(
    $("start"),
    {
      close: closeAll,
      follow: () => (closeAll(), keepPlace(), tourTo(0)),
      explore: () => {
        closeAll();
        S.view = "plant";
        if (S.layer === "inside" && !node()) sync({ push: true, fresh: true });
        else {
          layer("inside");
          S.view = "plant";
          sync({ fresh: true });
        }
      },
      scenarios: {
        pick: () => {
          closeAll();
          if (S.layer !== "real" || node()) layer("real");
          tray("scenes");
        },
        routes: () => {
          closeAll();
          ctx.take("good");
          tray("ways");
        },
      },
      run: () => (closeAll(), $("t-bench").onclick()),
    },
    over,
  );
  shows("start");
}
function mapView() {
  map($("map"), known, {
    here: node() ?? (S.layer === "inside" ? machineOf(here()) : S.layer === "touch" ? `T:${S.tp}` : `S:${S.sc}`),
    go: (id) => open(id),
    close: () => mapShow(false),
  });
}
function mapShow(on = $("map").hidden) {
  $("map").hidden = !on;
  $("t-map").setAttribute("aria-expanded", String(on));
  if (on) mapView();
}
function acts() {
  const d = drawn(),
    L = [],
    G = [],
    add = (t, f, o = {}) => L.push(btn(t, f, o));
  if (S.who)
    add("Hide the connections", () => {
      S.who = null;
      S.sel = null;
      back2();
    });
  else if (node()) {
    add(trail.length ? `Back to ${placeName(trail.at(-1))}` : "Close", back);
    if (shown.pages > 1 && d === "inner")
      add(`More parts (page ${S.pg + 1} of ${shown.pages})`, () => {
        S.pg = (S.pg + 1) % shown.pages;
        openInner(node());
        sync();
      });
    if (get(node()).kind === "machine") add("Show its connections", () => neighbours(node()));
    if (codeKind(get(node()))) add("Show code", () => section("Code", true));
  } else if (d === "real") {
    add(`All ${SCENARIOS.length} scenarios`, () => tray("scenes"));
  } else if (d === "touch") add(`Go inside: ${POINTS[S.tp].name}`, () => open(`T:${S.tp}`));
  else if (d === "device") {
    add("Back to all touchpoints", () => {
      leave();
      ghost("out");
      S.fw = null;
      sync({ fresh: true });
    });
    add("Why this step?", () => tray("why"));
    add("Show code", () => {
      open(`w:${S.tp}.${S.fw}`);
      section("Code", true);
    });
  } else {
    const z = (v, t) =>
      G.push(
        btn(
          t,
          () => {
            leave();
            if (S.view !== v) ghost(v === "plant" ? "out" : "in");
            S.view = v;
            S.wideView = v === "line" ? !!S.wideView : S.wideView;
            S.sel = null;
            sync({ push: true, fresh: true });
          },
          { "aria-pressed": String(S.view === v) },
        ),
      );
    z("plant", "All machines");
    z("line", "Follow a request");
    z("loop", "AI job loop");
    if (d === "plant") add("Show other routes", () => tray("flows"));
    if (d === "line") {
      add("Why this step?", () => tray("why"));
      add(S.wideView ? "Show one machine" : "Show the whole route", () => {
        S.wideView = !S.wideView;
        S.sel = null;
        sync();
      });
      const n = routesAt(R.steps[S.i].id).length;
      add(n ? `Compare routes (${n} from here)` : "Compare routes", () => tray("ways"));
      add("List every call", () => tray("time"));
    }
    if (d === "loop") {
      add("Why this step?", () => tray("why"));
      add("Pick another job", () => tray("jobs"));
    }
  }
  if (S.tour !== null) {
    L.length = G.length = 0;
    add("Leave the guided way", () => (leave(), sync()));
    const m = machineOf(here());
    if (m && !node()) add(`Go inside ${the(m)}`, () => open(m));
    if (["line", "device"].includes(d)) add("Why this step?", () => tray("why"));
  } else if (A.tour != null) add(`Back to the guided way, stop ${A.tour + 1}`, () => tourTo(A.tour));
  $("acts").replaceChildren(
    ...(G.length ? [h("div.group", { role: "group", "aria-label": "View" }, ...G)] : []),
    h("div.row", ...L),
  );
}
const VIEWS = { plant: "all machines", line: "the request", loop: "the AI job loop" },
  placeName = (s) =>
    s.open?.length
      ? cutTo(get(s.open.at(-1)).name, 28)
      : s.layer === "real"
        ? "the house"
        : s.layer === "touch"
          ? "the touchpoints"
          : VIEWS[s.view],
  codeKind = (n) => ["machine", "class", "function", "block", "module", "contract"].includes(n.kind),
  back2 = () => (trail.length ? back() : sync({ fresh: true }));
// The name of the stop before or after this one, for the buttons.
function nameAt(k) {
  const [n] = LEN(),
    d = drawn();
  if (d === "real" && S.tour === null) {
    const i = SCENARIOS.indexOf(scene());
    if (k > LEN()[1] && S.t >= lasts(scene()) - 0.15) return SCENARIOS[(i + 1) % SCENARIOS.length].title;
    return k > LEN()[1] ? "The next moment" : k >= 0 ? "The moment before" : "";
  }
  if (k < 0 || k >= n) return "";
  if (S.tour !== null) {
    const at = TOUR[k].at;
    return at.open
      ? "Inside the planner"
      : at.step
        ? get(`x:${MACHINE_OF[at.step]}`).name
        : at.fw
          ? cap(FLOW.find((f) => f.id === at.fw).title)
          : at.view
            ? "All machines"
            : "The house";
  }
  if (d === "line") return get(`x:${MACHINE_OF[R.steps[k].id]}`).name;
  if (d === "loop") return get(`x:${JS[k].machine}`).name;
  if (d === "device") return FLOW[k].title;
  if (d === "touch") return POINTS[TOUCH[k]].name;
  if (d === "inner") return get(stops()[k])?.name ?? "";
  const e = flowNow().edges[k];
  return e && !nearDept() ? get(`x:${e[1]}`).name : "";
}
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
  const after = nameAt(k + 1),
    before = nameAt(k - 1);
  $("next").replaceChildren(
    h("span", k >= n - 1 && !one && S.tour === null ? "Start again" : "Next"),
    k >= n - 1 && S.tour !== null ? h("small", "Where to go from here") : after ? h("small", after) : "",
  );
  $("back").replaceChildren(h("span", "Back"), before ? h("small", before) : "");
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
      h("h3", chip(iconOf(n), kindOf(n), 34), number(id), h("span", n.kind === "function" ? short(n) : n.name)),
      btn("✕", () => unselect(), { class: "close", "aria-label": "Close" }),
    ],
    row = h(
      "div.row",
      btn(["wire", "gap", "rule", "setting", "field"].includes(n.kind) ? "Show details" : "Go inside", () => open(id), {
        class: "main",
      }),
    );
  if (n.kind === "machine") {
    const s =
      drawn() === "loop"
        ? (JS.find((q, k) => q.machine === n.m.id && k === S.k) ?? JS.find((q) => q.machine === n.m.id))
        : drawn() === "plant" && S.on[0] && S.on[0] !== "request"
          ? null
          : stepAt(n.m.id);
    kids.push(
      p(h("small", `${cap(n.means)}.${n.cls ? ` In the code: ${n.cls.split(",")[0]}.` : ""}`)),
      s ? gdp(s) : p(n.says),
    );
    row.append(btn("Show its connections", () => neighbours(id)));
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
      p(n.says),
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
      btn(`Show ${the(`x:${other}`)} and its connections`, () => {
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
      p(n.says),
      h("details", h("summary", "Show code"), h("code", cutTo(n.b.t, 160))),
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
      n.why ? p(h("small", n.why)) : "",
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
      btn(which === "got" ? "Show what it became" : "Show what it was", () => side(which === "got" ? "gives" : "got"), {
        class: "main",
      }),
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
      h(
        "ul.choose",
        ...SCENARIOS.map((x) =>
          item(
            h("span", number(`S:${x.id}`), x.title),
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
            { lead: chip(x.icon, "people", 30), tag: tag(x.state) },
          ),
        ),
      ),
    ];
  if (kind === "flows")
    kids = [
      ...top("Routes through homie"),
      p(h("small", "Each route is one thing homie does. Switch on more than one to compare them.")),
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
      ...top("Compare routes"),
      R.id !== "good"
        ? h(
            "ul.choose",
            item("All goes well", "The usual route", () => {
              shut();
              take("good");
            }),
          )
        : "",
      here.length ? h("ul.choose", ...here.map(one)) : p("No other route leaves from this step."),
      h(
        "details",
        { open: !here.length || null },
        h("summary", `All ${ROUTES.length} routes`),
        h("ul.choose", ...ROUTES.filter((r) => !here.includes(r)).map(one)),
      ),
      R.id !== "good" ? compare() : "",
    ];
  }
  if (kind === "jobs")
    kids = [
      ...top("Pick another job"),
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
      h("h4", "How the loop can end"),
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
  if (kind === "why") {
    const d = drawn(),
      [n, k] =
        d === "line"
          ? [R.steps.length, S.i]
          : d === "loop"
            ? [JS.length, S.k]
            : [FLOW.length, FLOW.findIndex((f) => f.id === S.fw)],
      of = (i) => (d === "line" ? R.steps[i] : d === "loop" ? JS[i] : FLOW[i]),
      w = (d === "line" ? WHY.request : d === "loop" ? WHY.job : WHY.patch)[of(k)[d === "loop" ? "at" : "id"]],
      after = k + 1 < n ? of(k + 1) : null;
    kids = [
      ...top(of(k).title),
      h("h4", "Why this step exists"),
      p(w?.why ?? "It ends the job and gives its result to the person."),
      h("h4", "Without it"),
      p(w?.without ?? "No one would learn how the job ended."),
      h("h4", "What comes next"),
      after ? p(`${after.title}${/[.?!]$/.test(after.title) ? "" : "."}`) : p("Nothing. This is the last step."),
      after
        ? btn(
            `Go to step ${k + 2}`,
            () => {
              shut();
              leave();
              d === "line" ? to(k + 1) : d === "loop" ? toLoop(k + 1) : go(k + 1);
            },
            { class: "main" },
          )
        : "",
    ];
  }
  if (kind === "time") {
    el.classList.add("wide");
    kids = [
      ...top("Every call between machines, in order"),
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
    h("summary", "Side by side with the usual route"),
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
      .map((c) => [fileOwner(by.get(c.parent)?.at.split(":")[0]) ?? "web", fileOwner(c.at.split(":")[0]), c])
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
    h(
      "div",
      h("h2", { tabindex: "-1" }, number(id), n.kind === "function" ? short(n) : n.name),
      h("small", n.means ? `${KINDS[n.kind][1]}: ${n.means}` : KINDS[n.kind][1]),
    ),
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
          number(id),
          cutTo(n.name, 48),
          n.kind === "dept" && !on
            ? ""
            : n.kind === "dept"
              ? h("small", n.says)
              : n.kind === "machine" && n.means
                ? h("small", n.means)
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
const OVER = ["find", "about", "bench", "start"];
function closeAll() {
  for (const id of OVER) $(id).hidden = true;
  where?.close();
  $("app").inert = false;
}
function finder() {
  const inp = h("input", {
      type: "search",
      placeholder: "A name, a word or a number, like 3.2 or G12",
      "aria-label": "Search homie",
    }),
    out = h("div"),
    show = () => {
      const L = find(inp.value);
      out.replaceChildren(
        inp.value.trim().length < 2 && !L.length
          ? p(h("small", "Type two letters, or a number."))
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
                        number(id),
                        n.kind === "function" ? short(n) : n.name,
                        h(
                          "small",
                          `${KINDS[n.kind][1]}${deptOf(id) ? ` in ${deptOf(id).name}` : ""}${n.means ? `: ${n.means}` : ""}`,
                        ),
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
function about(at) {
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
        "Recorded runs use typed requests, simulated patches and a test store. The house illustrates the experience. Hardware, speech and planned scenarios are visual examples. Inside uses recorded runs and drawings that explain them.",
      ),
      p(
        "A machine is one class or file of homie, and has homie's own name for it. The departments are our way of grouping them.",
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
      h("h3", { id: "keys", tabindex: "-1" }, "Keys"),
      h(
        "dl.rows",
        ...[
          ["Left, right", "one step back or on"],
          ["U", "one level up"],
          ["W", "why this step exists"],
          ["M", "the map of what you have seen"],
          ["?", "this list"],
          ["Space", "play or pause"],
          ["Enter", "open what is selected"],
          ["Esc", "close, or go back to where you were"],
          ["/", "search"],
          ["1, 2, 3", "real life, touchpoints, inside"],
        ].map(([a, b]) => h("div", h("dt", a), h("dd", b))),
      ),
      h("p.soft", "Drawn with three.js (MIT licence). Typefaces: Anek and Fira Code (SIL Open Font License)."),
    ),
  );
  $("about").hidden = false;
  $("app").inert = true;
  $("about").querySelector("h2").setAttribute("tabindex", "-1");
  $("about").querySelector("h2").focus();
  if (at) {
    $(at).scrollIntoView?.({ block: "start" });
    $(at).focus();
  }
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
          "button.spot.wire",
          {
            type: "button",
            "data-go": id,
            "aria-label": `${get(id).name}. ${get(id).says}`,
            onclick: () => (S.sel === id ? open(id) : ((S.sel = id), (S.selKey = null), sync())),
          },
          h(
            "span.tip",
            h("b.no", get(id).no),
            cap(TRAVELS[id.slice(2)]?.gives ?? w.calls[0].fn.split(".").pop()),
            h(
              "small",
              c ? `${c} call${c > 1 ? "s" : ""}, back comes ${TRAVELS[id.slice(2)]?.gets}` : "Not used by this request",
            ),
          ),
        );
      e.w = w;
      e.used = c;
      if (S.sel === id) e.classList.add("sel");
      $("spots").append(e);
      return e;
    });
  const top = [...wireEls].sort((a, b) => b.used - a.used).slice(0, 9);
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
  for (const e of [...wireEls].sort((a, b) => b.used - a.used)) {
    const m = e.w.mid;
    if (!m) {
      e.hidden = true;
      continue;
    }
    e.hidden = false;
    const [w, hh] = [e.offsetWidth || 44, e.offsetHeight || 44],
      one = { x: Math.max(4, Math.min(st.W - w - 4, m[0] - w / 2)), y: m[1] - hh / 2, w, h: hh };
    apart([one], taken);
    e.style.transform = `translate(${Math.round(one.x)}px, ${Math.round(one.y)}px)`;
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
  if (S.tour !== null && d === "real" && S.t < A.until) {
    S.t = Math.min(A.until, S.t + dt);
    more = true;
  }
  if (S.play) {
    more = true;
    if (d === "real" && S.tour === null) {
      S.t = Math.min(lasts(scene()), S.t + dt);
      drive2();
      if (S.t >= lasts(scene())) {
        S.play = false;
        drive();
      }
    } else {
      A.rest = (A.rest ?? 0) + dt;
      const wait =
        S.tour !== null
          ? 7
          : d === "line"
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
$("t-about").onclick = () => about();
$("t-start").onclick = () => startView();
$("t-map").onclick = () => mapShow();
$("up").onclick = upward;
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
$("t-from").onclick = () => about();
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
for (const id of OVER)
  $(id).onclick = (e) => {
    if (e.target === $(id)) closeAll();
  };
globalThis.addEventListener("keydown", (e) => {
  if (!A.ready || e.ctrlKey || e.metaKey || e.altKey) return;
  const inBox = /^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName ?? "") && e.target.id !== "track",
    over = OVER.some((id) => !$(id).hidden);
  if (e.key === "Escape") {
    if (over) return closeAll();
    if (!$("menu").hidden) return where.close();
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
  } else if (e.key === "?") about("keys");
  else if (e.key === "u" || e.key === "U") upward();
  else if (e.key === "m" || e.key === "M") mapShow();
  else if (e.key === "w" || e.key === "W") {
    if (["line", "loop", "device"].includes(drawn())) tray("why");
  } else if (e.key === " " && !onBtn) {
    e.preventDefault();
    playing(!S.play);
  } else if (e.key === "Enter" && !onBtn && S.sel && get(S.sel)) open(S.sel);
  else if ("123".includes(e.key) && e.key) layer(["real", "touch", "inside"][+e.key - 1]);
});
const steps1 = () => R.steps;
export {
  A,
  press,
  spots,
  neighbours,
  drawn,
  tray,
  finder,
  ctx,
  TOUR,
  tourTo,
  noOf,
  steps1 as steps,
  upward,
  startView,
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
  const recordings = {
    add: "one",
    two: "two-at-once",
    which: "each-list",
    undo: "undo-elsewhere",
    lang: "languages",
    both: "both-hear",
  };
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
  if (!hash) startView();
  else hint("Press anything in the picture to see what it is. Press it again to go inside.");
})();
ready.catch((error) => {
  console.error(error);
  $("loading").textContent = "Walkthrough data is incomplete. Rebuild with docs/walkthrough/open and reload.";
});
