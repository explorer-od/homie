// The names and pins of each picture: what they say, and where in the picture they belong.
import { POINTS, SCENES } from "../data.js";
import { BLOCK, KINDS, W, cap, get, the } from "../atlas/nodes.js";
import { ACTIVE } from "../plant/device.js";
import { HUB, PATCH, PHONES, SHOP } from "../plant/home.js";
import { IDS, PORTS } from "../plant/line.js";
import { RING } from "../plant/ring.js";
import { TOUCH } from "../plant/touch.js";
import { cut } from "./say.js";
import { shown, stops } from "./parts.js";
import { A, P, S, T, active, drawn, edgeNow, machineAt, nearDept, node, scene, steps } from "./state.js";

const at = (x, y, z) => new T.Vector3(x, y, z);
const SIGN = { works: "✓", part: "–", design: "", open: "?" };
const COLOUR = { works: "var(--ok)", part: "var(--ask)", design: "var(--plan)", open: "var(--soft)" };

// ---- the house: scenes, patches, and what is said just now
const part = (act) => (S.t - act.from) / act.long;
function patch(id, q, small) {
  const act = scene().acts.find((x) => x.at === id && active(x));
  const asks = act?.says && part(act) < 0.42 && !act.late;
  const hears = act && part(act) > (act.late ? 0.6 : 0.84) && (act.answer || act.shown);
  const quiet = !S.play && !scene().acts.some(active) && !small;
  if (!asks && !hears) return { id: `T:${id}`, pos: at(q.x, q.y + 0.75, q.z), label: q.name, name: quiet };
  return {
    id: `T:${id}`,
    pos: at(q.x + (id === "fridge" ? 1.2 : 2.6), q.y - 0.1, q.z + (id === "bathroom" ? 1.5 : 0.6)),
    label: asks || act.answer ? `“${asks ? act.says : act.answer}”` : act.shown,
    name: true,
    cls: asks ? "say" : "answer",
  };
}
function outside(id, kind, pos, name) {
  const act = scene().acts.find((x) => x.at === kind && active(x));
  const words = act && (part(act) < 0.55 ? act.says : (act.answer ?? ""));
  return { id, pos, label: act ? `“${words}”` : name, name: !!act, cls: act ? "say" : "" };
}
const thinking = (act) => act.kind !== "ask" && active(act) && part(act) > 0.44 && part(act) < 0.6;
function real({ small }) {
  const pin = (s) => ({
    id: `S:${s.id}`,
    pos: at(s.pin[0], 0.35, s.pin[1]),
    pin: s.icon,
    colour: COLOUR[s.state],
    mark: SIGN[s.state],
    dash: s.state === "design",
    label: s.title,
    now: s.id === S.sc,
  });
  return [
    ...(small ? [] : SCENES.map(pin)),
    ...Object.entries(PATCH).map(([id, q]) => patch(id, q, small)),
    outside("T:phone", "phone", at(PHONES.asha.x, 1.5, PHONES.asha.z), "Approving phone"),
    outside("T:tools", "tool", at(SHOP.x, 1.7, SHOP.z), "Tool server"),
    {
      id: "L:inside",
      pos: at(HUB.x, 2.35, HUB.z),
      label: "homie's computer",
      sub: "Go inside",
      name: !small || scene().acts.some(thinking),
    },
  ];
}

// ---- touchpoints, and the parts of a patch
const touch = ({ small, W: width }) =>
  TOUCH.map((id) => ({
    id: `T:${id}`,
    pos: at(A.scenes.touch.items[id].position.x, 2.05, 0),
    label: POINTS[id].name,
    name: !small || id === S.tp,
    now: id === S.tp,
    tight: width < 1250,
  }));
function device({ small, W: width }) {
  const { list, at: places, hub } = A.scenes.device;
  const busy = ACTIVE[S.fw] ?? [];
  const middle = places[busy[0] ?? "chip"]?.position.x ?? 0;
  const label = (id) => {
    const { x } = places[id].position;
    return {
      id: `h:${S.tp}.${id}`,
      pos: at(x, 0.42, 0.2),
      label: get(`h:${S.tp}.${id}`).name,
      name: !small || Math.abs(x - middle) < 2.4,
      now: busy.includes(id),
      tight: width < 1100,
    };
  };
  return [
    ...list.filter((id) => id !== "patch").map(label),
    { id: "T:computer", pos: at(hub.position.x, 0.42, 0.2), label: "homie's computer", name: !small },
  ];
}

// ---- all machines
export const linked = (id) => {
  const own = id?.slice(2);
  const out = new Set([own]);
  if (id?.startsWith("x:"))
    for (const { from, to } of Object.values(W.wires)) {
      if (from === own) out.add(to);
      if (to === own) out.add(from);
    }
  return out;
};
function plant({ small, W: width }) {
  const { spot } = A.scenes.plant;
  const near = nearDept();
  const busy = edgeNow()?.slice(0, 2) ?? [];
  const depts = busy.map((id) => get(`x:${id}`).dept);
  const friends = S.who ? linked(S.who) : new Set();
  const department = (d) => ({
    id: `D:${d.id}`,
    pos: spot.get(`D:${d.id}`),
    label: d.name,
    name: !near && ((!small && !S.who) || depts.includes(d.id)),
    cls: "dept",
    tight: width < 1200,
  });
  const machine = (m) => {
    const hot = busy.includes(m.id);
    const pos = spot.get(`x:${m.id}`);
    return {
      id: `x:${m.id}`,
      pos: near ? pos.clone().setY(1.95) : pos,
      label: m.name,
      sub: near ? `${cap(m.means)}${m.planned ? ". Not built yet" : ""}` : "",
      name: !!near || (hot && !S.who) || friends.has(m.id),
      now: hot && !near,
      tight: width < 900,
      low: !near,
    };
  };
  return [
    ...W.plant.depts.filter((d) => !near || d.id === near).map(department),
    ...W.plant.machines.filter((m) => !near || m.dept === near).map(machine),
  ];
}

// ---- one request on its line, from far or at one machine
const SOCKET = {
  clock: "harness/ports/clock.py#ClockPort",
  engine: "harness/ports/engine.py#EnginePort",
  tools: "harness/ports/tools.py#ToolPort",
  store: "harness/ports/storage.py#StorePort",
};
const stationOf = (step) => (step.id === "catch" ? "dispatch" : step.id);
function line({ small }) {
  const { at: places } = A.scenes.line;
  const now = steps()[S.i];
  if (A.zoom <= 0.5) {
    const { p, m } = places.get(stationOf(now));
    const id = machineAt(now.id);
    return [{ id, pos: at(p.x, m.h + 0.12, p.z + 0.3), w: 2.4, h: 2, big: true, label: `Go inside ${the(id)}` }];
  }
  const station = (id) => {
    const { p, m } = places.get(id);
    const step = steps().findIndex((x) => stationOf(x) === id);
    const here = stationOf(now) === id;
    return {
      id: machineAt(id),
      key: id,
      pos: at(p.x, m.h + 0.95, p.z),
      label: id === "send" ? "Web server, again" : get(machineAt(id)).name,
      sub: step < 0 ? "Not on this route" : `Step ${step + 1}`,
      name: here || (!small && [IDS[0], "store"].includes(id)),
      now: here,
      step,
      faded: step < 0,
    };
  };
  const port = (q) => ({
    id: `c:${SOCKET[q.id]}`,
    pos: at(q.x + 0.4, 1.5, q.z),
    label: `${q.port}: ${q.real}`,
    sub: q.idle ? "Not used by this request" : "",
  });
  return [...IDS.map(station), ...(small ? [] : PORTS.map(port))];
}

// ---- the job loop
const TWICE = { settle: ["budget", "Budget, again"], phone: ["desk", "Approving phone"] };
function loop({ small }) {
  const ring = A.scenes.loop;
  const now = P.job.steps[S.k];
  const stop = (id) => {
    const [machine, label] = TWICE[id] ?? [id, get(`x:${id}`).name];
    const here = now.id === id;
    return {
      id: `x:${machine}`,
      key: `r-${id}`,
      pos: ring.spotOf(id),
      label,
      name: here || (!small && ["engine", "planner", "answers"].includes(id)),
      now: here,
      at: id,
    };
  };
  return [
    ...Object.keys(RING)
      .filter((id) => ring.spotOf(id))
      .map(stop),
    {
      id: "l:job",
      pos: at(0, 0.5, -0.4),
      label: now.round ? `Round ${now.round} of ${P.job.max_rounds ?? 6}` : "The loop",
      sub: P.job.hold ? `At most ${P.job.hold.seconds} seconds` : "",
      name: true,
    },
    ...(small ? [] : [{ id: "y:request", pos: at(6.6, 1.2, -7), label: "A known phrase skips this loop", name: S.k === 0 }]),
  ];
}

// ---- the parts of an opened thing
function inner() {
  const { spot } = A.scenes.inner;
  const now = stops()[S.at];
  return shown.items.map((id) => {
    const n = get(id);
    const told = ["function", "machine", "class"].includes(n.kind) && n.says;
    return {
      id,
      pos: spot.get(id) ?? at(0, 0, 0),
      label: cut(n.name, n.kind === "block" ? 54 : 34),
      sub: n.b ? BLOCK[n.b.k][1] : told ? cut(n.says.split(". ")[0], 46) : KINDS[n.kind][1],
      name: true,
      tight: true,
      below: true,
      now: now === id,
    };
  });
}

const LABELS = { real, touch, device, plant, line, loop, inner };
export const labels = () => LABELS[drawn()](A.stage);
