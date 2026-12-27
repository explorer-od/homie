// Everything that can be opened, as one map: the parts read from homie's code, and the machines, departments, touchpoints, scenarios, wires and steps drawn on top of them.
import { load, NAMES, TRAVELS } from "../data.js";
import { SCENARIOS, STATE } from "../plant/scenarios.js";
import { POINTS, FLOW } from "../plant/touchpoints.js";
import { PARTNAME } from "../plant/device.js";
export const W = {
  N: {},
  plant: null,
  flow: null,
  gaps: null,
  flows: null,
  loops: null,
  contracts: null,
  ready: false,
};
export const STEP_OF = {
  web: ["receive", "send"],
  door: ["door"],
  contracts: ["check"],
  runtime: ["dispatch", "catch"],
  registry: ["shelf"],
  planner: ["words"],
  gate: ["gate"],
  undo: ["note"],
  runner: ["do"],
  records: ["record"],
  store: ["store"],
  answers: ["sentence"],
  delivery: ["fit"],
  patch: ["say"],
};
export const MACHINE_OF = Object.fromEntries(Object.entries(STEP_OF).flatMap(([m, s]) => s.map((x) => [x, m])));
export const KINDS = {
  home: ["home", "The whole of homie"],
  layer: ["board", "A layer"],
  dept: ["board", "Department"],
  machine: ["gear", "Machine"],
  folder: ["shelf", "Folder"],
  module: ["file", "Module"],
  testfile: ["file", "Test file"],
  class: ["pack", "Class"],
  function: ["code", "Function"],
  test: ["stamp", "Test"],
  paper: ["file", "File"],
  rule: ["stamp", "Rule"],
  contract: ["envelope", "Contract"],
  field: ["note", "Field of a contract"],
  item: ["shelf", "Skill"],
  ability: ["tools", "Ability"],
  setting: ["control", "Setting"],
  table: ["database", "Stored table"],
  list: ["board", "List"],
  gap: ["question", "Gap"],
  touch: ["link", "Touchpoint"],
  part: ["chip", "Part of a patch"],
  firmware: ["chip", "Step inside the patch"],
  scenario: ["home", "Scenario"],
  wire: ["link", "Connection"],
  packet: ["envelope", "What travels"],
  block: ["gear", "Inner part"],
  state: ["database", "Kept state"],
  flow: ["send", "Route"],
  loop: ["wait", "Loop"],
  port: ["socket", "Port"],
  person: ["person", "Somebody at home"],
};
const N = W.N,
  put = (id, kind, name, parent, o = {}) => (N[id] = { id, kind, name, parent, inside: [], ...o });
export const BLOCK = {
  if: ["control", "Condition"],
  loop: ["wait", "Loop"],
  lock: ["vault", "Lock"],
  clock: ["clock", "Time limit"],
  try: ["question", "Error handling"],
  with: ["pack", "While this is open"],
  return: ["send", "Returns"],
  raise: ["trash", "Error"],
  call: ["arm", "Call"],
  state: ["database", "Saves a value"],
  set: ["note", "Works out a value"],
  next: ["link", "Next round"],
  def: ["code", "Inner function"],
  catch: ["question", "If it fails"],
  else: ["control", "Otherwise"],
  end: ["trash", "Always at the end"],
};
export async function world() {
  if (W.ready) return W;
  const [a, plant, flow, gaps, flows, loops, contracts] = await Promise.all(
    ["atlas", "plant", "flow", "gaps", "flows", "loops", "contracts"].map((f) => load(f)),
  );
  Object.assign(W, { plant, flow, gaps, flows, loops, contracts });
  Object.assign(N, a);
  for (const g of gaps.gaps) {
    const n = N[`g:${g.id}`];
    if (n) n.says = g.today;
  }
  for (const n of Object.values(N))
    if (n.kind === "setting")
      n.says = n.says
        .replace(/^- /, "")
        .replace(/\s+([.,])/g, "$1")
        .replace(/ {2,}/g, " ")
        .trim();
  const root = N.root;
  root.says =
    "A private helper for one home: patches you talk to, a small computer that does the work, and nothing that listens unless you hold a patch.";
  root.inside = ["L:real", "L:touch", "L:inside", "gaps", ...plant.depts.map((d) => `D:${d.id}`)];
  root.files = Object.values(a)
    .filter((n) => n.parent === "root" && n.id !== "gaps")
    .map((n) => n.id);
  put("L:real", "layer", "Real life", "root", {
    says: "The whole home, the people in it, and 16 things that happen there.",
    icon: "home",
  });
  put("L:touch", "layer", "Touchpoints", "root", {
    says: "Every way in and out of homie: four patches, a phone, the computer, the web server and tool servers.",
    icon: "link",
  });
  put("L:inside", "layer", "Inside", "root", {
    says: "The machines that do the work, down to the lines of code.",
    icon: "gear",
  });
  for (const d of plant.depts)
    put(`D:${d.id}`, "dept", d.name, "root", {
      means: d.means,
      icon: d.icon,
      says: d.job,
      dept: d.id,
      folders: d.folders,
    });
  for (const m of plant.machines) {
    put(`x:${m.id}`, "machine", m.name, `D:${m.dept}`, {
      means: m.means,
      icon: m.icon,
      color: m.kind === "plan" ? "station" : m.kind,
      says: m.job,
      cls: m.cls,
      dept: m.dept,
      inside: [...m.inside],
      m,
      state: m.planned ? "planned" : m.state,
    });
    N[`D:${m.dept}`].inside.push(`x:${m.id}`);
  }
  for (const n of Object.values(a))
    if (n.kind === "folder" && (!N[n.parent] || N[n.parent].dept !== n.dept || n.parent === "root")) {
      const D = N[`D:${n.dept ?? "documents"}`];
      if (D && D.id !== n.id) {
        n.up = D.id;
        D.inside.push(n.id);
      }
    }
  // folders whose parent lies in another department stay reachable from both
  for (const f of flows)
    put(`y:${f.id}`, "flow", f.name, "L:inside", {
      says: f.what,
      f,
      inside: [...new Set(f.edges.flatMap((e) => [`x:${e[0]}`, `x:${e[1]}`]))],
    });
  N["L:inside"].inside = [...flows.map((f) => `y:${f.id}`), "l:job", ...plant.depts.map((d) => `D:${d.id}`)];
  put("l:job", "loop", "The AI job loop", "L:inside", {
    says: "Pick one action, ask the gate, do it, read the result, and round again. Six rounds at most.",
    inside: ["x:planner", "x:jobs", "x:budget", "x:registry", "x:engine", "x:gate", "x:runner", "x:desk"],
    code: "d:harness/runner/jobs.py#Jobs._work",
  });
  for (const [id, p] of Object.entries(POINTS)) {
    put(`T:${id}`, "touch", p.name, "L:touch", {
      says: p.now,
      p,
      color: p.kind,
      icon: id === "web" ? "link" : id === "computer" ? "computer" : id,
      state: p.state,
      dept: { phone: "devices", computer: "coordination", web: "access", tools: "outside" }[id] ?? "devices",
    });
    N["L:touch"].inside.push(`T:${id}`);
    for (const q of p.open ? ["talk", "chip", ...p.parts] : []) {
      put(`h:${id}.${q}`, "part", PARTNAME[q], `T:${id}`, {
        icon: q === "talk" ? "button" : q,
        part: q,
        state: "planned",
        says: PARTSAYS[q],
        dept: "devices",
      });
      N[`T:${id}`].inside.push(`h:${id}.${q}`);
    }
    if (p.open) {
      for (const f of FLOW) {
        put(`w:${id}.${f.id}`, "firmware", cap(f.id), `T:${id}`, {
          icon: f.icon,
          says: f.title,
          f,
          at: id,
          state: "planned",
          dept: "devices",
        });
        N[`T:${id}`].inside.push(`w:${id}.${f.id}`);
      }
    } else
      N[`T:${id}`].inside.push(
        ...{
          phone: ["f:app", "k:homie.approval/1"],
          computer: ["x:setup", "x:runtime", "f:harness/app"],
          web: ["x:web", "f:harness/adapters/web"],
          tools: ["x:mcp", "i:demo.shop", "f:harness/adapters/mcp_client"],
        }[id].filter((x) => N[x]),
      );
  }
  for (const s of SCENARIOS) {
    put(`S:${s.id}`, "scenario", s.title, "L:real", { says: s.line, s, icon: s.icon, state: s.state });
    N["L:real"].inside.push(`S:${s.id}`);
  }
  // wires: who calls whom, one for each pair of machines
  W.wires = {};
  for (const c of plant.calls) {
    if (!N[`x:${c.from}`] || !N[`x:${c.to}`]) continue;
    const id = `e:${c.from}>${c.to}`;
    (W.wires[id] ??= { from: c.from, to: c.to, calls: [] }).calls.push(c);
  }
  for (const f of flows)
    for (const [a, b, fn, node] of f.edges)
      if (a !== b) {
        const id = `e:${a}>${b}`;
        const w = (W.wires[id] ??= { from: a, to: b, calls: [] });
        if (!w.calls.length) w.calls.push({ from: a, to: b, fn, node, n: 0 });
      }
  for (const [id, w] of Object.entries(W.wires))
    put(id, "wire", `${N[`x:${w.from}`].name} to ${theirs(w.to)}`, `x:${w.from}`, {
      says: `${cap(the(w.from))} gives ${TRAVELS[id.slice(2)]?.gives ?? "a call"}, and gets back ${TRAVELS[id.slice(2)]?.gets ?? "its result"}.`,
      gives: TRAVELS[id.slice(2)]?.gives,
      gets: TRAVELS[id.slice(2)]?.gets,
      w,
      dept: N[`x:${w.from}`].dept,
    });
  for (const p of Object.values(N))
    if (p.port) {
      p.icon = "socket";
      p.color = "port";
    } else if (p.fits) {
      p.icon = "plug";
      p.color = "port";
    }
  for (const [id, list] of Object.entries(flow.keep))
    if (N[id])
      for (const [name, line, what, lock] of list) {
        const k = `v:${id}.${name}`;
        put(k, "state", name.replace(/^_/, ""), id, {
          raw: name,
          file: N[id].file,
          line,
          end: line,
          says: lock ? "A lock: only one at a time gets past it." : `Kept in this object as self.${name}.`,
          what,
          lock,
          dept: N[id].dept,
        });
        (N[id].keeps ??= []).push(k);
      }
  number(plant.numbers);
  W.byName = new Map();
  for (const n of Object.values(N))
    for (const k of [n.name, n.owner && `${n.owner}.${n.name}`])
      if (k) (W.byName.get(k) ?? W.byName.set(k, []).get(k)).push(n.id);
  W.ready = true;
  return W;
}
// One number for everything, and never two: 3.2.4 for machines and their parts, T1 for touchpoints, S1 for scenarios,
// G1 for gaps. The numbers of the parts come from the build.
function number(given) {
  for (const [id, no] of Object.entries(given)) if (N[id]) N[id].no = no;
  Object.keys(POINTS).forEach((id, i) => {
    const T = N[`T:${id}`];
    T.no = `T${i + 1}`;
    T.inside.filter((x) => x.startsWith("h:")).forEach((x, k) => (N[x].no = `${T.no}.${k + 1}`));
  });
  SCENARIOS.forEach((s, i) => (N[`S:${s.id}`].no = `S${i + 1}`));
  W.gaps.gaps.forEach((g, i) => (N[`g:${g.id}`].no = `G${i + 1}`));
  W.flows.forEach((f, i) => (N[`y:${f.id}`].no = `R${i + 1}`));
  for (const [id, w] of Object.entries(W.wires)) N[id].no = `${N[`x:${w.from}`].no} → ${N[`x:${w.to}`].no}`;
}
// An inner part of a function counts on from the function's own number.
export function noOf(id) {
  const n = get(id);
  if (!n) return "";
  if (n.kind === "block" && n.no === undefined) {
    const up1 = noOf(n.parent),
      k = insideOf(n.parent).indexOf(id);
    n.no = up1 && k >= 0 ? `${up1}.${k + 1}` : "";
  }
  return n.no ?? "";
}
const THE = Object.fromEntries(NAMES.machines.map((m) => [m.id, m.the])),
  theirs = (id) => THE[id].replace(/^the /, "");
// A machine inside a sentence: "the registry".
export const the = (id) => THE[id.replace(/^x:/, "")] ?? low(get(id)?.name);
const PARTSAYS = {
  talk: "Homie listens only while this is held.",
  chip: "The small computer in every patch. It runs the patch's program.",
  mic: "Turns your voice into numbers, only while you hold the patch.",
  speaker: "Says the answer.",
  light: "Shows that homie hears you, and how it went.",
  screen: "Shows the answer, when the patch has one.",
  button: "For yes, no and next, without speaking.",
  buzzer: "A quiet sign for the night.",
};
export const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s),
  low = (s) => (/^(AI|Got|[A-Z]{2}|[A-Z][a-z]+[A-Z])/.test(s) ? s : s ? s[0].toLowerCase() + s.slice(1) : s);
// ---- the small parts of a function: `b:<function>@3.in.0` is the first thing inside its fourth part
const fnOf = (id) => id.slice(2, id.lastIndexOf("@")),
  pathOf = (id) => id.slice(id.lastIndexOf("@") + 1);
export function blocks(fn, path = "") {
  let list = W.flow.flow[fn];
  if (!list) return [];
  let holder = null;
  const out = [],
    P = path ? path.split(".") : [];
  for (let i = 0; i < P.length; i += 2) {
    holder = list?.[+P[i]];
    const k = P[i + 1];
    if (!holder) return [];
    if (k === undefined) {
      return branch(fn, path, holder);
    }
    list = k.startsWith("on") ? holder.on[+k.slice(2)].in : holder[k];
  }
  (list ?? []).forEach((b, i) => out.push(blockNode(`b:${fn}@${path ? `${path}.` : ""}${i}`, b)));
  return out;
}
function branch(fn, path, b) {
  const out = [],
    sub = (k, name, kind, list, l) => {
      if (!list?.length) return;
      if (kind === null) list.forEach((x, i) => out.push(blockNode(`b:${fn}@${path}.${k}.${i}`, x)));
      else
        out.push(
          blockNode(`b:${fn}@${path}.${k}`, {
            k: kind,
            t: name,
            l: l ?? [list[0].l[0], list.at(-1).l[1]],
            group: list,
          }),
        );
    };
  if (b.group) return b.group.map((x, i) => blockNode(`b:${fn}@${path}.${i}`, x));
  if (b.k === "if") {
    if (b.else?.length) {
      sub("in", "Yes", "with", b.in);
      sub("else", "No", "else", b.else);
    } else sub("in", "", null, b.in);
  } else {
    sub("in", "", null, b.in);
    (b.on ?? []).forEach((h, i) => sub(`on${i}`, h.t, "catch", h.in, h.l));
    sub("end", "Always at the end", "end", b.end);
    sub("else", "Otherwise", "else", b.else);
  }
  return out;
}
export const blockOf = (id) => {
  const fn = fnOf(id),
    P = pathOf(id).split(".");
  let list = W.flow.flow[fn],
    b = null;
  for (let i = 0; i < P.length; i++) {
    const k = P[i];
    if (i % 2 === 0) {
      b = list?.[+k];
      if (!b) return null;
      list = null;
    } else {
      if (k.startsWith("on")) {
        const h = b.on[+k.slice(2)];
        list = h.in;
        b = { k: "catch", t: h.t, l: h.l, group: h.in };
      } else {
        list = b[k];
        if (!list) return null;
        b = {
          k: { in: "with", else: "else", end: "end" }[k],
          t: { in: b.k === "if" ? "Yes" : "Inside", else: b.k === "if" ? "No" : "Otherwise", end: "Always at the end" }[
            k
          ],
          l: [list[0].l[0], list.at(-1).l[1]],
          group: list,
        };
      }
    }
  }
  return b;
};
// An inner part is named by what it does. A branch is named by when it runs.
const GROUP = {
  Yes: "Runs if the condition holds.",
  No: "Runs if the condition doesn't hold.",
  Otherwise: "Runs if none of the others fits.",
  "Always at the end": "Runs in any case, also after an error.",
};
export const plain = (b) => {
  if (b.k === "catch") return `If this fails with ${b.t}`;
  if (b.group || !b.s) return b.t;
  return b.s.replace(/\.$/, "");
};
function blockNode(id, b) {
  if (N[id]) return N[id];
  const fn = fnOf(id),
    F = N[fn],
    P = pathOf(id).split("."),
    up = P.length > 1 ? P.slice(0, P.length % 2 ? -2 : -1).join(".") : "";
  return (N[id] = {
    id,
    kind: "block",
    name: plain(b),
    parent: up ? `b:${fn}@${up}` : fn,
    inside: [],
    file: F.file,
    line: b.l[0],
    end: b.l[1],
    b,
    fn,
    icon: BLOCK[b.k]?.[0],
    says: b.s ?? GROUP[b.t] ?? (b.k === "catch" ? `Runs if this error appears: ${b.t}.` : BLOCK[b.k]?.[1]),
    dept: F.dept,
    spec: F.spec,
  });
}
export function get(id) {
  if (N[id]) return N[id];
  if (id?.startsWith("b:")) {
    const b = blockOf(id);
    if (b) {
      const n = blockNode(id, b),
        up = get(n.parent);
      if (!up) n.parent = n.fn;
      return n;
    }
  }
  return null;
}
// ---- where a part sits: homie, then the department, the machine, the class, the part
export function up(id) {
  const n = get(id);
  if (!n || id === "root") return null;
  if (n.up) return n.up;
  if (n.kind === "module" && W.plant.own[n.file]) return `x:${W.plant.own[n.file]}`;
  if (n.kind === "module" && /harness\/(ports\/storage|adapters\/sqlcipher\/store)\.py$/.test(n.file)) return "x:store";
  if (n.parent === "root" && !["L:", "D:"].includes(id.slice(0, 2)) && id !== "gaps") return "D:documents";
  return n.parent;
}
export function path(id) {
  const out = [];
  let k = id,
    guard = 0;
  while (k && guard++ < 24) {
    out.unshift(k);
    k = up(k);
  }
  if (out[0] !== "root") out.unshift("root");
  return out;
}
export const deptOf = (id) => {
    const d = get(id)?.dept;
    return d ? N[`D:${d}`] : null;
  },
  machineOf = (id) =>
    path(id)
      .filter((x) => x.startsWith("x:"))
      .at(-1) ?? null;
// What a part is made of, in the order it runs or is written.
export function insideOf(id) {
  const n = get(id);
  if (!n) return [];
  if (n.kind === "function" && !n.test) return blocks(id).map((x) => x.id);
  if (n.kind === "block") {
    const sub = blocks(n.fn, id.slice(id.lastIndexOf("@") + 1));
    return sub.length ? sub.map((x) => x.id) : (n.b.go ?? []).filter((x) => N[x]);
  }
  if (n.kind === "class") return [...n.inside, ...(n.keeps ?? [])];
  if (n.kind === "wire") return [...new Set(n.w.calls.map((c) => c.node ?? nodeFor(c.file, c.fn)).filter(Boolean))];
  if (n.kind === "folder") return [...n.inside];
  return n.inside.filter((x) => get(x));
}
export const nodeFor = (file, fn) => {
  const q = String(fn).replace(/\.?<locals>\.?/g, "."),
    try1 = `d:${file}#${q}`;
  if (N[try1]) return try1;
  const cut = `d:${file}#${q.split(".").slice(0, 2).join(".")}`;
  if (N[cut]) return cut;
  const one = `d:${file}#${q.split(".")[0]}`;
  return N[one] ? one : N[`c:${file}#${q.split(".")[0]}`] ? `c:${file}#${q.split(".")[0]}` : null;
};
// ---- finding things
const RANK = [
  "machine",
  "dept",
  "class",
  "contract",
  "scenario",
  "touch",
  "flow",
  "loop",
  "function",
  "rule",
  "setting",
  "gap",
  "module",
  "folder",
  "table",
  "ability",
  "item",
  "firmware",
  "part",
  "state",
  "field",
  "paper",
  "wire",
  "test",
  "testfile",
];
export function find(q, max = 40) {
  q = q.trim().toLowerCase();
  const byNo = Object.values(N).filter((n) => n.no && n.no.toLowerCase() === q),
    under = /\d$/.test(q)
      ? Object.values(N).filter((n) => n.no?.toLowerCase().startsWith(`${q}.`) && n.kind !== "block")
      : [];
  if (byNo.length) return [...new Set([...byNo, ...under])].slice(0, max).map((n) => n.id);
  if (q.length < 2) return [];
  const out = [];
  for (const n of Object.values(N)) {
    if (n.kind === "block") continue;
    const names =
        `${n.name} ${n.means ?? ""} ${n.cls ?? ""} ${n.raw ?? ""} ${n.owner ? `${n.owner}.${n.name}` : ""} ${n.kind === "paper" || n.kind === "module" || n.kind === "folder" ? (n.file ?? n.path ?? "") : ""}`.toLowerCase(),
      at = names.indexOf(q),
      said =
        at < 0 && q.length > 3
          ? String(n.says ?? "")
              .toLowerCase()
              .indexOf(q)
          : -1;
    if (at < 0 && said < 0) continue;
    out.push([
      (at < 0 ? 500 : at > 0 && /\w/.test(names[at - 1]) ? 60 : 0) +
        (names.split(" ")[0] === q || n.name.toLowerCase() === q ? -100 : 0) +
        RANK.indexOf(n.kind) * 3 +
        Math.min(20, n.name.length / 4),
      n.id,
    ]);
  }
  return out
    .sort((a, b) => a[0] - b[0])
    .slice(0, max)
    .map((x) => x[1]);
}
export { STATE };
export { source } from "../data.js";
