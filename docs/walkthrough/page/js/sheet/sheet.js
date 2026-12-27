// One detail sheet for everything: always the same sections in the same order. A section opens when it's asked for,
// and an empty one says why it is empty.
import { h, p } from "../dom.js";
import { BLOCK, KINDS, W, get, insideOf } from "../atlas/nodes.js";
import { linker, list, tag } from "./bits.js";
import { contract } from "./contract.js";
import { abilities, duties, instructions, limits } from "./duty.js";
import { foldersOf } from "./holds.js";
import { overview } from "./overview.js";
import { codePart, specPart } from "./papers.js";
import { passed } from "./passed.js";
import { claimsAbout, testsPart } from "./proof.js";
import { talks } from "./talks.js";
import { errors, log, tries } from "./trouble.js";

const MANY = {
  class: "Classes",
  ability: "Abilities",
  state: "What it keeps",
  block: "Inner parts",
  paper: "Files",
  part: "Parts of the patch",
  firmware: "What its program does",
  touch: "Touchpoints",
};
const SMALLEST = {
  field: "None. A field is the smallest part of a contract.",
  setting: "None. A setting is one value.",
  rule: "None. A rule is one sentence. Its tests are below.",
  gap: "None. A gap is something that isn't there.",
  test: "None are drawn for a test. Its code is below.",
  paper: "None. It's a paper.",
  state: "None. It's one kept value.",
  ability: "None. An ability is a line in a skill's file.",
  scenario: "None. A scenario is a use of the parts, not a part.",
};

function inside(n, ctx, go) {
  const ids = insideOf(n.id);
  if (!ids.length) return { why: SMALLEST[n.kind] ?? "None. This is the smallest part. Its code is below." };
  const step = (id) => {
    const x = get(id);
    return h("li", { class: ctx.ran(id) ? "ran" : null }, h("small", x.b ? BLOCK[x.b.k][1] : KINDS[x.kind][1]), go(id));
  };
  if (["function", "block"].includes(n.kind)) return { count: ids.length, build: () => h("ol.plain", ...ids.map(step)) };
  const groups = Object.entries(Object.groupBy(ids, (id) => get(id).kind));
  const title = (kind, own) => h("h4", `${MANY[kind] ?? `${KINDS[kind][1]}s`} (${own.length})`);
  return { count: ids.length, build: () => h("div", ...groups.map(([kind, own]) => h("div", title(kind, own), list(go, own)))) };
}

function worked(n, ctx, go) {
  const step = n.kind === "machine" ? ctx.stepAt(n.m.id) : null;
  const calls = ctx.callsOf(n.id);
  if (step || calls.length || ["wire", "touch", "scenario", "firmware"].includes(n.kind))
    return { count: calls.length > 1 ? calls.length : null, build: () => passed(n, ctx, go, step, calls) };
  return {
    why: ["function", "class", "machine", "module", "block"].includes(n.kind)
      ? "None. The request that is playing didn't use this part."
      : "None. It isn't something that works on a request.",
  };
}

function tests(n, go) {
  const ruled = ["machine", "dept", "folder"].includes(n.kind)
    ? foldersOf(n).flatMap((f) => f.inside.filter((x) => x.startsWith("r:")))
    : (n.rules ?? (n.f?.by ?? []).map((x) => `r:${x}`));
  const TESTED = {
    machine: () => n.inside.flatMap((x) => get(x)?.tests ?? []),
    module: () => [...n.inside.flatMap((x) => get(x)?.tests ?? []), ...(n.tests ?? [])],
    block: () => get(n.fn).tests ?? [],
    contract: () => get(n.cls)?.tests ?? [],
  };
  const rules = [...new Set(ruled)].filter((id) => get(id)?.kind === "rule");
  const others = [...new Set(TESTED[n.kind]?.() ?? n.tests ?? [])];
  const count = rules.length + others.length + claimsAbout(n).length;
  if (count) return { count, build: () => testsPart(n, rules, others, go) };
  return {
    why:
      n.state === "planned" || n.kind === "part"
        ? "None yet. There is no code to test."
        : "None found that names it. Other tests may still run it.",
  };
}

function gapsOf(n) {
  const ids = new Set(n.gaps ?? []);
  const at = (of) => W.gaps.gaps.filter((g) => g.machines?.some(of)).forEach((g) => ids.add(`g:${g.id}`));
  if (n.kind === "machine") at((id) => id === n.m.id);
  if (n.kind === "dept") at((id) => get(`x:${id}`)?.dept === n.dept);
  if (n.kind === "loop") at((id) => ["jobs", "budget", "engine"].includes(id));
  if (["class", "module"].includes(n.kind))
    for (const x of n.inside.map(get)) for (const y of [x, ...x.inside.map(get)]) (y?.gaps ?? []).forEach((g) => ids.add(g));
  if (n.s?.gap) ids.add(`g:${n.s.gap}`);
  if (["home", "list"].includes(n.kind)) at(() => true);
  return [...ids].filter(get);
}
function gaps(n, go) {
  const ids = gapsOf(n);
  if (!ids.length) return { why: "None noted." };
  return {
    count: ids.length,
    build: () => h("ul.plain", ...ids.map((id) => h("li", go(id), " ", tag(get(id).state), h("span", ` ${get(id).says}`)))),
  };
}

// ctx: what is playing, and what can be asked of it.
export const SECTIONS = {
  Overview: (n, ctx, go) => ({ build: () => overview(n, go) }),
  Inside: inside,
  "Got, did, passes on": worked,
  Responsibilities: (n, ctx, go) => duties(n, go),
  Instructions: instructions,
  Abilities: (n, ctx, go) => abilities(n, go),
  Limits: limits,
  Contract: (n, ctx, go) => contract(n, go),
  Code: codePart,
  Spec: (n, ctx, go) => specPart(n, go),
  Errors: errors,
  Tries: (n, ctx, go) => tries(n, go),
  Log: log,
  Connections: talks,
  Tests: (n, ctx, go) => tests(n, go),
  Gaps: (n, ctx, go) => gaps(n, go),
};
export function sheet(id, ctx) {
  const n = get(id);
  const go = linker(ctx.open);
  return Object.entries(SECTIONS).map(([name, make]) => ({ name, count: null, build: null, ...make(n, ctx, go) }));
}
