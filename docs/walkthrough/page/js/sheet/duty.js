// What a part must do, may never do, is told, can do, and where its limits are.
import { h, p } from "../dom.js";
import { source } from "../data.js";
import { W, get, machineOf } from "../atlas/nodes.js";
import { inline } from "../atlas/md.js";
import { code, dl, lazy, list } from "./bits.js";
import { foldersOf, functionsIn, modulesOf } from "./holds.js";

const section = (title, body) => h("div", h("h4", title), body);
const LANGUAGE = { en: "English", mr: "Marathi", hi: "Hindi" };
const CONFIG = "c:harness/runner/job_types.py#JobConfig";

export function duties(n, go) {
  if (n.kind === "rule") return { build: () => p(...inline(n.says, go)) };
  const folders = ["machine", "dept", "folder", "module", "class", "function", "block"].includes(n.kind) ? foldersOf(n) : [];
  const owns = [...new Set(folders.flatMap((f) => f.owns ?? []))];
  const never = [...new Set(folders.flatMap((f) => f.never ?? []))];
  if (!owns.length && !never.length)
    return {
      why: ["touch", "part", "firmware"].includes(n.kind)
        ? "Its papers say it. Open the spec below."
        : "None of its own. Duties are given to folders, and every part shares those of its folder.",
    };
  const lines = (texts) => h("ul", ...texts.map((x) => h("li", ...inline(x, go))));
  const shares = ["class", "function", "block", "module"].includes(n.kind);
  return {
    count: owns.length + never.length,
    build: () =>
      h(
        "div",
        shares ? p("It shares the duties of its folder, ", go(folders[0].id), ".") : "",
        owns.length ? section("Owns", lines(owns)) : "",
        never.length ? section("Must never", lines(never)) : "",
      ),
  };
}

// ---- what tells a machine how to behave, word for word. Only the engine is told in words.
const phrases = (abilities) =>
  abilities.map((a) =>
    section(
      a.name,
      h("ul.plain", ...a.phrases.map(([of, text]) => h("li", h("small", `${LANGUAGE[of] ?? of} `), code(text)))),
    ),
  );

function engineTold(ctx, go) {
  const job = ctx.loop?.goal ? ctx.loop : W.loops[0];
  const { goal } = job;
  const words = async () => {
    const text = await source("harness/adapters/adk/engine.py");
    const [, inner] = /INSTRUCTION = \(([\s\S]*?)\n\)/.exec(text);
    return h("blockquote", [...inner.matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((x) => x[1]).join("") + goal.language);
  };
  const offer = (o) =>
    h("li", get(`a:${o.ability_id}`) ? go(`a:${o.ability_id}`, o.ability_id) : code(o.ability_id), h("span", ` ${o.description}`));
  return h(
    "div",
    p("This is the only machine in homie that is told what to do in words."),
    section("The instruction", lazy(words)),
    section(`The request, as sent in ${job.title}`, h("blockquote", goal.text)),
    section(`What it may ask for: ${goal.offers.length} tools`, h("ul.plain", ...goal.offers.map(offer))),
    p("Its limits stand in ", go(CONFIG), "."),
    h("p.soft", "In this run a written script plays the AI, so it didn't read the words."),
  );
}

const all = (kind) => Object.values(W.N).filter((x) => x.kind === kind);
const TOLD = {
  engine: engineTold,
  planner: (ctx, go) =>
    h(
      "div",
      p("The phrases it compares with. They stand in the skills' files, such as ", go("i:homie.lists"), "."),
      ...phrases(all("ability").filter((x) => x.phrases?.length)),
    ),
  contracts: (ctx, go) =>
    section("The contracts it checks against", h("ul.plain", ...all("contract").map((x) => h("li", go(x.id), ` ${x.says}`)))),
  jobs: (ctx, go) => p("Its limits stand in ", go(CONFIG), "."),
  budget: (ctx, go) => p("Its limits stand in ", go(CONFIG), "."),
  patch: (ctx, go) => p("By the plan, one small file for each kind of patch says which parts it has: ", go("f:patch/boards"), "."),
};

const setting = (n, go) =>
  h(
    "div",
    p("The owner sets it before homie starts."),
    h("ul.plain", ...(n.places ?? []).map(([file, line]) => h("li", go(get(`m:${file}`) ? `m:${file}` : n.id, `${file}:${line}`)))),
  );
const BY_KIND = {
  ability: (n) => h("div", p("The engine is given this description:"), h("blockquote", n.says), ...phrases([{ ...n, phrases: n.phrases ?? [] }])),
  item: (n, go) => h("ul", ...n.inside.map((x) => h("li", go(x), ` ${get(x).says}`))),
  loop: (n, go) => p("Its limits stand in ", go(CONFIG), "."),
  home: (n, go) => p("homie's own rules stand in ", go("p:CONSTITUTION.md", "its constitution"), ". Every part keeps to them."),
  setting,
};

export function instructions(n, ctx, go) {
  if (BY_KIND[n.kind]) return { build: () => BY_KIND[n.kind](n, go) };
  if (["function", "block"].includes(n.kind))
    return { why: "Nothing of its own. It follows its code, line by line. What its machine is told stands in the machine's sheet." };
  const machine = machineOf(n.id);
  if (n.kind !== "machine")
    return machine && ["class", "module"].includes(n.kind)
      ? { build: () => p("Its machine is told what to do: ", go(machine), ".") }
      : { why: n.kind === "dept" ? "Each machine in it has its own." : "None. Nothing tells it what to do." };
  const files = modulesOf(n).map((m) => m.file);
  const settings = all("setting").filter((s) => s.places?.some(([file]) => files.includes(file)));
  const told = TOLD[n.m.id];
  if (!told && !settings.length)
    return { why: n.state === "planned" ? "None yet. It isn't built." : "Nothing but its code, and the fixed values under Limits." };
  return {
    count: settings.length || null,
    build: () =>
      h(
        "div",
        told ? told(ctx, go) : p("No words tell this machine what to do. It follows its code, and these settings."),
        settings.length ? section("Settings the owner can change", list(go, settings.map((s) => s.id))) : "",
      ),
  };
}

export function abilities(n, go) {
  if (n.kind === "part") return { build: () => p(n.says) };
  let own = [];
  if (n.kind === "item") own = n.inside;
  else if (["class", "module", "machine"].includes(n.kind))
    own = functionsIn(n.id)
      .filter((f) => !f.name.startsWith("_"))
      .map((f) => f.id);
  if (own.length) return { count: own.length, build: () => list(go, own) };
  return {
    why: ["function", "block"].includes(n.kind)
      ? "One: it does what its name says. See Overview."
      : "None that others can call.",
  };
}

// ---- limits: values fixed in the code, and what a contract allows
const RULE = {
  const: "always",
  minLength: "at least this many letters:",
  maxLength: "at most this many letters:",
  enum: "one of",
  maxItems: "at most this many:",
  minItems: "at least this many:",
  pattern: "must fit",
};
const shown = (value) => (Array.isArray(value) ? value.join(", ") : String(value));
const allowed = (limits) =>
  Object.entries(limits)
    .map(([name, value]) => `${RULE[name] ?? name} ${shown(value)}`)
    .join("; ");

function limitRows(n) {
  if (n.kind === "field") return Object.entries(n.limits ?? {}).map(([a, b]) => [RULE[a] ?? a, shown(b)]);
  if (n.kind === "contract")
    return n.inside
      .map(get)
      .filter((x) => Object.keys(x.limits ?? {}).length)
      .map((x) => [x.name, allowed(x.limits)]);
  const number = /^[\d._*()\s+-]+$/;
  const fields = (n.kind === "loop" ? get(CONFIG) : n).fields ?? [];
  const fixed = ["machine", "module"].includes(n.kind)
    ? modulesOf(n).flatMap((m) =>
        (m.consts ?? [])
          .filter((c) => number.test(c.v))
          .map((c) => [c.n, h("span", code(c.v), h("small", ` ${m.name}, line ${c.l}`))]),
      )
    : [];
  return [
    ...(n.args ?? [])
      .filter((a) => /deadline|max_|limit|ttl/.test(a.n))
      .map((a) => [a.n, a.d ? `${a.d} unless told otherwise` : "given by the caller"]),
    ...fields.filter((x) => /^[\d.]+$/.test(x.d ?? "")).map((x) => [x.n, x.d]),
    ...fixed,
  ];
}
export function limits(n) {
  const rows = limitRows(n);
  if (rows.length) return { count: rows.length, build: () => dl(rows) };
  return {
    why: ["class", "function", "block"].includes(n.kind)
      ? "None of its own. The fixed values of its file are in the file's own sheet."
      : "None of its own.",
  };
}
