// One detail sheet for everything. Always the same sections in the same order; a section opens when it's asked for, and an empty one says why it is empty.
import { h, p, btn, tree } from "../dom.js";
import { codeView } from "../code.js";
import { github } from "../data.js";
import { chip, icon, KIND } from "../plant/icons.js";
import {
  W,
  get,
  up,
  path,
  insideOf,
  source,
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
import { markdown, inline } from "./md.js";
import { FACTS, VERDICT } from "../line/facts.js";
import { told as instructed } from "./told.js";
const LIMIT = {
  const: "always",
  minLength: "at least this many letters:",
  maxLength: "at most this many letters:",
  enum: "one of",
  maxItems: "at most this many:",
  minItems: "at least this many:",
  pattern: "must fit",
};
export const SECTIONS = [
  "Overview",
  "Inside",
  "Got, did, passes on",
  "Responsibilities",
  "Instructions",
  "Abilities",
  "Limits",
  "Contract",
  "Code",
  "Spec",
  "Errors",
  "Tries",
  "Log",
  "Talks to",
  "Tests",
  "Gaps",
];
const TAG = {
  built: ["ok", "Built"],
  "partly built": ["part", "Partly built"],
  planned: ["plan", "Not built yet"],
  ok: ["ok", "Works today"],
  part: ["part", "Partly built"],
  plan: ["plan", "Designed, not built"],
  works: ["ok", "Works in simulation"],
  design: ["plan", "Designed, not built"],
  open: ["new", "Open question"],
  unbuilt: ["plan", "Not built"],
  partly: ["part", "Partly built"],
  faulty: ["bad", "Goes wrong"],
  blocked: ["part", "A rule forbids it"],
  undecided: ["part", "Undecided"],
};
export const tag = (s) => {
  const t = TAG[s] ?? [/^built/i.test(s) ? "ok" : /^part/i.test(s) ? "part" : "plan", s.split(/[(;.]/)[0].trim()];
  return h(`span.tag.${t[0]}`, t[1]);
};
export const kindOf = (n) =>
    n.color ??
    {
      dept: "station",
      layer: "station",
      home: "station",
      machine: "station",
      contract: "outside",
      table: "storage",
      state: "storage",
      touch: "device",
      part: "device",
      firmware: "device",
      port: "port",
      person: "people",
      wire: "port",
    }[n.kind] ??
    "people",
  iconOf = (n) => n.icon ?? KINDS[n.kind]?.[0] ?? "file";
// A name that opens the thing it names.
export const linker = (open) => (id, label) => {
  const n = get(id);
  return n
    ? h(
        "button.link",
        {
          type: "button",
          "data-go": id,
          onclick: (e) => {
            e.stopPropagation();
            open(id);
          },
        },
        label ?? n.name,
      )
    : (label ?? id);
};
export const code = (s) => h("code", s),
  short = (n) => (n.kind === "function" && n.owner ? `${n.owner}.${n.name}` : n.name);
const rowOf = (go, id, more = null) => {
  const n = get(id);
  return n ? h("li", go(id, short(n)), n.says || more ? h("span", ` ${more ?? n.says}`) : "") : null;
};
const list = (go, ids, more) => {
  const L = [...new Set(ids)].filter((x) => get(x));
  if (L.length <= 12) return h("ul.plain", ...L.map((x) => rowOf(go, x, more?.(x))));
  return h(
    "div",
    h("ul.plain", ...L.slice(0, 10).map((x) => rowOf(go, x, more?.(x)))),
    h(
      "details",
      h("summary", `${L.length - 10} more`),
      h("ul.plain", ...L.slice(10).map((x) => rowOf(go, x, more?.(x)))),
    ),
  );
};
const dl = (rows) =>
  h(
    "dl.rows",
    ...rows
      .filter(([, v]) => v !== null && v !== undefined && v !== "")
      .map(([a, b]) => h("div", h("dt", a), h("dd", b))),
  );
export const twoSided = (got, gives, says = ["Before", "After"]) => {
  const face = (c, t) => h("div.face", h("small", t), h("b", cap(c.what)), dl(c.rows.map(([k, v]) => [k, v]))),
    old = new Map(got.rows.map(([k, v]) => [k, v])),
    back = face(gives, says[1]);
  [...back.querySelectorAll("dl > div")].forEach((d, i) => {
    const [k, v] = gives.rows[i] ?? [];
    if (old.get(k) !== v) d.classList.add("new");
  });
  const box = h("div.flip", h("div.turn", face(got, says[0]), back)),
    b = btn("Turn it over", () => {
      const on = box.classList.toggle("over");
      b.textContent = on ? "Turn it back" : "Turn it over";
      box.querySelectorAll(".face")[0].inert = on;
      box.querySelectorAll(".face")[1].inert = !on;
    });
  box.querySelectorAll(".face")[1].inert = true;
  return h("div", box, b, h("p.soft", "Marked lines are new or changed."));
};

const OUTDATED = "Homie's code has changed here since this was written.";

// ---- what a part and everything in it says about errors, limits and so on
const fnsIn = (id, deep = 3) => {
  const n = get(id);
  if (!n || deep < 0) return [];
  if (n.kind === "function") return [n];
  if (n.kind === "block") return [get(n.fn)];
  if (["class", "module", "machine"].includes(n.kind))
    return [...new Set(n.inside.flatMap((x) => fnsIn(x, deep - 1)))].filter((x) => !x.test);
  return [];
};
const modsOf = (n) => {
  if (n.kind === "machine")
    return [
      ...new Set(
        n.inside.flatMap((x) => {
          const q = get(x);
          return q?.file?.endsWith(".py") ? [get(`m:${q.file}`)] : [];
        }),
      ),
    ].filter(Boolean);
  if (n.kind === "module") return [n];
  if (n.file?.endsWith(".py")) return [get(`m:${n.file}`)].filter(Boolean);
  return [];
};
const foldersOf = (n) => {
  if (n.kind === "folder") return [n];
  if (n.kind === "dept") return n.folders.map((f) => get(`f:${f}`)).filter(Boolean);
  if (n.spec) {
    const f = n.spec.replace(/\/?SPEC\.md$/, "");
    return [get(f ? `f:${f}` : "root")].filter(Boolean);
  }
  if (n.kind === "machine")
    return [...new Set(modsOf(n).map((m) => m.spec))]
      .map((s) => get(`f:${s?.replace(/\/SPEC\.md$/, "")}`))
      .filter(Boolean);
  return [];
};
const collect = (n, key) => {
  const own = n.b ? walk(n.b).filter((b) => b.k === { raises: "raise", catches: "catch" }[key]) : [];
  return n.b
    ? own.map((b) => [b.go?.[0] ?? b.t, b.l[0], n.fn])
    : fnsIn(n.id).flatMap((f) => (f[key] ?? []).map(([a, l]) => [a, l, f.id]));
};
const walk = (b) => [
  b,
  ...["in", "else", "end", "group"].flatMap((k) => (b[k] ?? []).flatMap(walk)),
  ...(b.on ?? []).flatMap((x) => [{ k: "catch", t: x.t, l: x.l }, ...x.in.flatMap(walk)]),
];
export const loopsOf = (n) =>
  fnsIn(n.id).flatMap((f) =>
    (W.flow.flow[f.id] ?? [])
      .flatMap((b, i) => find(b, `${i}`))
      .filter(([b]) => b.k === "loop")
      .map(([b, q]) => [`b:${f.id}@${q}`, f, b]),
  );
function find(b, q) {
  return [
    [b, q],
    ...["in", "else", "end"].flatMap((k) => (b[k] ?? []).flatMap((x, i) => find(x, `${q}.${k}.${i}`))),
    ...(b.on ?? []).flatMap((o, j) => o.in.flatMap((x, i) => find(x, `${q}.on${j}.${i}`))),
  ];
}
export const partsOf = (n, kinds) =>
  n.kind === "block"
    ? []
    : fnsIn(n.id).flatMap((f) =>
        (W.flow.flow[f.id] ?? [])
          .flatMap((b, i) => find(b, `${i}`))
          .filter(([b]) => kinds.includes(b.k))
          .map(([b, q]) => [`b:${f.id}@${q}`, f, b]),
      );

// ctx: { run, steps, i, open, callsOf(id), ran(id), loop }
export function sheet(id, ctx) {
  const n = get(id),
    go = linker(ctx.open),
    m = machineOf(id),
    M = m && get(m),
    step = n.kind === "machine" ? ctx.stepAt(n.m.id) : null,
    facts = n.kind === "machine" ? FACTS[STEP_OF[n.m.id]?.[0]] : null,
    out = [],
    F = foldersOf(n),
    mods = modsOf(n),
    calls = ctx.callsOf(id);
  const add = (name, count, build, why) => out.push({ name, count, build: build ?? null, why });
  add("Overview", null, () => overview(n, ctx, go));
  const ins = insideOf(id);
  add(
    "Inside",
    ins.length,
    ins.length
      ? () =>
          n.kind === "function" || n.kind === "block"
            ? h(
                "ol.plain",
                ...ins.map((x) => {
                  const q = get(x);
                  return h(
                    "li",
                    { class: ctx.ran(x) ? "ran" : null },
                    h("small", q.b ? BLOCK[q.b.k][1] : KINDS[q.kind][1]),
                    go(x),
                  );
                }),
              )
            : groups(go, ins)
      : null,
    {
      field: "None. A field is the smallest part of a contract.",
      setting: "None. A setting is one value.",
      rule: "None. A rule is one sentence. Its tests are below.",
      gap: "None. A gap is something that isn't there.",
      test: "None are drawn for a test. Its code is below.",
      paper: "None. It's a paper.",
      state: "None. It's one kept value.",
      ability: "None. An ability is a line in a skill's file.",
      scenario: "None. A scenario is a use of the parts, not a part.",
    }[n.kind] ?? "None. This is the smallest part. Its code is below.",
  );
  // got, did, passes on
  const real = step || calls.length || n.kind === "wire" || n.kind === "touch" || n.f?.got || n.kind === "scenario";
  add(
    "Got, did, passes on",
    calls.length > 1 ? calls.length : null,
    real ? () => passed(n, ctx, go, step, calls) : null,
    ["function", "class", "machine", "module", "block"].includes(n.kind)
      ? "None. The request that is playing didn't use this part."
      : "None. It isn't something that works on a request.",
  );
  const owns = [
      ...(n.kind === "machine" ? (n.m.decides ?? []).map((x) => `Decides: ${x}`) : []),
      ...F.flatMap((f) => f.owns ?? []),
    ],
    never = [...new Set([...(n.kind === "machine" ? (n.m.never ?? []) : []), ...F.flatMap((f) => f.never ?? [])])];
  const hasDuty =
    ["machine", "dept", "folder", "module", "class", "function", "block"].includes(n.kind) &&
    (owns.length || never.length);
  add(
    "Responsibilities",
    hasDuty ? owns.length + never.length : null,
    hasDuty
      ? () =>
          h(
            "div",
            ["class", "function", "block", "module"].includes(n.kind)
              ? p("It shares the duties of its folder, ", go(F[0].id), ".")
              : "",
            owns.length ? h("div", h("h4", "Owns"), h("ul", ...owns.map((x) => h("li", ...inline(x, go))))) : "",
            never.length
              ? h("div", h("h4", "Must never"), h("ul", ...never.map((x) => h("li", ...inline(x, go)))))
              : "",
          )
      : n.kind === "rule"
        ? () => p(...inline(n.says, go))
        : null,
    n.kind === "touch" || n.kind === "part" || n.kind === "firmware"
      ? "Its papers say it. Open the spec below."
      : "None of its own. Duties are given to folders, and every part shares those of its folder.",
  );
  const told = instructed(n, ctx, go);
  add("Instructions", told.count, told.build, told.why);
  const pub = ["class", "module", "machine"].includes(n.kind)
    ? fnsIn(id).filter((f) => !f.name.startsWith("_"))
    : n.kind === "item"
      ? n.inside.map(get)
      : [];
  add(
    "Abilities",
    pub.length || null,
    pub.length
      ? () =>
          list(
            go,
            pub.map((x) => x.id),
          )
      : n.kind === "part"
        ? () => p(n.says)
        : null,
    n.kind === "function" || n.kind === "block"
      ? "One: it does what its name says. See Overview."
      : "None that others can call.",
  );
  const cons = (["machine", "module"].includes(n.kind) ? mods : []).flatMap((x) =>
      (x.consts ?? []).filter((c) => /^[\d._*()\s+-]+$/.test(c.v)).map((c) => [c, x]),
    ),
    lim = [
      ...(n.m?.limits ?? []).map((l) => [l.stale ? `${l.says} ${OUTDATED}` : l.says, l]),
      ...(n.args ?? [])
        .filter((a) => /deadline|max_|limit|ttl/.test(a.n))
        .map((a) => [`${a.n}: ${a.t}${a.d ? `, ${a.d} unless told otherwise` : ", given by the caller"}`]),
    ],
    fl =
      n.kind === "field"
        ? Object.entries(n.limits ?? {})
        : n.kind === "contract"
          ? n.inside
              .map(get)
              .filter((x) => Object.keys(x.limits ?? {}).length)
              .map((x) => [
                x.name,
                Object.entries(x.limits)
                  .map(([a, b]) => `${LIMIT[a] ?? a} ${Array.isArray(b) ? b.join(", ") : b}`)
                  .join("; "),
              ])
          : [],
    defs = (n.kind === "loop" ? get("c:harness/runner/job_types.py#JobConfig").fields : (n.fields ?? [])).filter((x) =>
      /^[\d.]+$/.test(x.d ?? ""),
    );
  add(
    "Limits",
    lim.length + cons.length + fl.length + defs.length,
    lim.length + cons.length + fl.length + defs.length
      ? () =>
          h(
            "div",
            lim.length ? h("ul", ...lim.map(([t]) => h("li", t))) : "",
            fl.length ? dl(fl.map(([a, b]) => [a, Array.isArray(b) ? b.join(", ") : String(b)])) : "",
            defs.length ? dl(defs.map((x) => [x.n, x.d])) : "",
            cons.length
              ? h(
                  "div",
                  h("h4", "Fixed in the code"),
                  dl(cons.map(([c, x]) => [c.n, h("span", code(c.v), h("small", ` ${x.name}, line ${c.l}`))])),
                )
              : "",
          )
      : null,
    ["class", "function", "block"].includes(n.kind)
      ? "None of its own. The fixed values of its file are in the file's own sheet."
      : "None of its own.",
  );
  const con = contractOf(n, go, ctx);
  add("Contract", con.count, con.build, con.why);
  const C = codeOf(n);
  add(
    "Code",
    null,
    C ? () => codePart(n, C, ctx, go) : null,
    n.kind === "dept" || n.kind === "layer" || n.kind === "home"
      ? "None of its own. The machines inside have it."
      : n.kind === "gap"
        ? "None. That is the gap."
        : n.kind === "scenario"
          ? "None of its own. The machines it passes have it."
          : n.kind === "flow"
            ? "None of its own. Open a machine or a method above."
            : n.state === "planned"
              ? "None in the repo yet."
              : "None. It is made of other parts; open them.",
  );
  const S = specsOf(n);
  add(
    "Spec",
    S.length > 1 ? S.length : null,
    S.length
      ? () =>
          h(
            "div",
            ...S.map((f, i) =>
              h(
                "details",
                { open: S.length === 1 || null },
                h("summary", f),
                lazy(async () => {
                  const t = await source(f);
                  return h(
                    "div.paper",
                    t === undefined
                      ? p(
                          "This paper isn't in the page. ",
                          h("a", { href: github(f), target: "_blank", rel: "noopener" }, "Read it on GitHub"),
                        )
                      : f.endsWith(".md")
                        ? markdown(t, go, f)
                        : h("pre", { tabindex: "0" }, t),
                  );
                }),
              ),
            ),
            outdated(n),
          )
      : null,
    n.kind === "scenario" || n.kind === "flow"
      ? "None. It's an example of ours. The specs are with the parts it uses."
      : "None. No paper of homie's describes it.",
  );
  errors(n, facts, go, ctx, add);
  tries(n, facts, go, add);
  log(n, facts, go, ctx, add);
  talks(n, go, ctx, add);
  const T = testsOf(n);
  add(
    "Tests",
    T.rules.length + T.tests.length,
    T.rules.length || T.tests.length
      ? () =>
          h(
            "div",
            T.rules.length
              ? h(
                  "div",
                  h("h4", "Rules it must keep"),
                  h(
                    "ul.plain",
                    ...T.rules.map((r) =>
                      h(
                        "li",
                        go(r),
                        " ",
                        get(r).says,
                        h(
                          "small",
                          get(r).tests?.length
                            ? ` ${get(r).tests.length} test${get(r).tests.length > 1 ? "s" : ""}`
                            : " No test is named after this rule.",
                        ),
                      ),
                    ),
                  ),
                )
              : "",
            T.tests.length ? h("div", h("h4", "Tests that use it"), list(go, T.tests)) : "",
          )
      : null,
    n.state === "planned" || ["part", "firmware", "touch"].includes(n.kind)
      ? "None yet. There is no code to test."
      : n.kind === "gap"
        ? "None. Nothing tests what isn't there."
        : "None found that names it. Other tests may still run it.",
  );
  const G = gapsOf(n, ctx);
  add(
    "Gaps",
    G.length,
    G.length
      ? () =>
          h(
            "ul.plain",
            ...G.map((g) => {
              const x = get(g);
              return h("li", go(g), " ", tag(x.state), h("span", ` ${x.says}`));
            }),
          )
      : null,
    "None noted.",
  );
  return out.map((s) => ({ ...s, why: s.build ? null : (s.why ?? "None.") }));
}
export const lazy = (make) => {
  const box = h("div", p("One moment."));
  let on = false;
  const run = () => {
    if (on) return;
    on = true;
    Promise.resolve()
      .then(make)
      .then(
        (x) => box.replaceChildren(x),
        (e) => {
          console.error(e);
          box.replaceChildren(p(`This could not be shown: ${e.message}`));
        },
      );
  };
  queueMicrotask(() => {
    const d = box.closest?.("details");
    if (d && !d.open && !globalThis.showAll) d.addEventListener("toggle", run, { once: true });
    else run();
  });
  box.run = run;
  return box;
};
const groups = (go, ids) => {
  const by = {};
  for (const x of ids) {
    const n = get(x);
    if (n) (by[n.kind] ??= []).push(x);
  }
  return h("div", ...Object.entries(by).map(([k, v]) => h("div", h("h4", `${many(k)} (${v.length})`), list(go, v))));
};
const MANY = {
    class: "Classes",
    ability: "Abilities",
    dept: "Departments",
    state: "What it keeps",
    field: "Fields",
    block: "Inner parts",
    layer: "Layers",
    list: "Lists",
    paper: "Files",
    part: "Parts of the patch",
    firmware: "What its program does",
    flow: "Ways through the plant",
    home: "homie",
    touch: "Touchpoints",
  },
  many = (k) => MANY[k] ?? `${KINDS[k][1]}s`;

function overview(n, ctx, go) {
  const D = deptOf(n.id),
    m = machineOf(n.id),
    chain = path(n.id).slice(0, -1),
    rows = [
      ["What it is", KINDS[n.kind][1] + (n.cls ? "" : "")],
      [
        "In the code",
        n.kind === "contract"
          ? n.cls
            ? go(n.cls)
            : null
          : n.cls
            ? h(
                "span",
                ...String(n.cls)
                  .split(", ")
                  .flatMap((c, i) => {
                    const hit = (W.byName.get(c) ?? []).find((x) => x.startsWith("c:"));
                    return [i ? ", " : "", hit ? go(hit, code(c)) : code(c)];
                  }),
              )
            : n.kind === "function"
              ? code(`${short(n)}(${(n.args ?? []).map((a) => a.n).join(", ")})`)
              : n.kind === "class"
                ? h("span", code(n.name), n.bases?.length ? ` (${n.bases.join(", ")})` : "")
                : null,
      ],
      ["Department", D && n.kind !== "dept" ? go(D.id) : null],
      ["Machine", m && m !== n.id ? go(m) : null],
      [
        "Where",
        n.file
          ? h(
              "span",
              go(n.file.endsWith(".py") ? `m:${n.file}` : get(`p:${n.file}`) ? `p:${n.file}` : n.id, n.file),
              n.line && n.kind !== "module" ? `, line ${n.line}${n.end > n.line ? ` to ${n.end}` : ""}` : "",
            )
          : n.path
            ? code(n.path)
            : null,
      ],
      [
        n.kind === "machine" && n.state !== "planned" ? "Remembers" : "State",
        n.kind === "machine" && n.state !== "planned"
          ? n.state
          : n.state && n.kind !== "gap"
            ? h(
                "span",
                tag(n.state),
                n.kind === "folder"
                  ? ` ${n.state
                      .replace(/^[^(;]*[(;]?/, "")
                      .replace(/\)$/, "")
                      .slice(0, 260)}`
                  : "",
              )
            : null,
      ],
      [
        "Port",
        n.fits
          ? h("span", "An adapter. It plugs into ", go(n.fits), ".")
          : n.port
            ? h(
                "span",
                "A socket. What fits: ",
                ...n.port.flatMap((x, i) => [
                  i ? ", " : "",
                  go(x),
                  /Fake|NoEngine/.test(get(x).name) ? " (stand-in)" : "",
                ]),
              )
            : null,
      ],
    ];
  if (n.kind === "gap") {
    const g = W.gaps.gaps.find((x) => `g:${x.id}` === n.id);
    if (g.at.some((a) => a.stale)) rows.push(["Out of date?", OUTDATED]);
    rows.push(
      ["Today", g.today],
      ["You notice", g.hears],
      ["It needs", g.needs],
      ["How we know", g.how],
      [
        "Where",
        g.at?.length
          ? h(
              "span",
              ...g.at.flatMap((a, i) => [
                i ? ", " : "",
                go(nodeAt(a.file, a.line), `${a.file.split("/").pop()}:${a.line}`),
              ]),
            )
          : null,
      ],
    );
  }
  if (n.kind === "touch")
    rows.push(
      ["Hardware", n.p.hard],
      ["Software", n.p.soft],
      ["Sends", h("span", ...inline(n.p.sends, go))],
      ["Gets", h("span", ...inline(n.p.gets, go))],
      ["When homie is away", n.p.off],
    );
  if (n.kind === "firmware")
    rows.push(
      ["Module", `patch/${n.f.module}`],
      ["Rule", h("span", go(`r:${n.f.rule[0]}`, n.f.rule[0]), ` ${n.f.rule[1]}`)],
    );
  if (n.kind === "scenario") rows.push(["It passes", h("span", ...passes(n, go))]);
  if (n.kind === "rule") rows.push(["It must hold", n.says], ["The tests try", n.breaks]);
  if (n.kind === "field")
    rows.push(
      ["Type", n.type],
      ["Needed", n.required ? "yes" : "no"],
      ["Written by", n.by?.[0]],
      ["Read by", n.by?.[1]],
    );
  if (n.kind === "ability") rows.push(...Object.entries(n.facts ?? {}).map(([a, b]) => [a, String(b)]));
  if (n.kind === "state") rows.push(["Starts as", code(n.what)]);
  if (n.kind === "block") rows.push(["In code", code(n.b.t)]);
  if (n.kind === "folder" && n.level) rows.push(["Level", n.level]);
  if (n.kind === "function" && n.gives) rows.push(["Hands back", code(n.gives)]);
  return h(
    "div",
    n.says && !["gap", "rule"].includes(n.kind) ? h("p.big", ...inline(n.says, go)) : "",
    dl(rows),
    n.kind === "dept"
      ? h("p.soft", "A department is our way of grouping homie's folders. Its machines are inside.")
      : "",
    n.kind === "scenario" && n.s.note ? h("p.soft", n.s.note) : "",
    n.kind === "flow"
      ? h(
          "ol.plain",
          ...n.f.edges.map(([a, b, fn, node, , w]) =>
            h(
              "li",
              go(`x:${a}`),
              a === b ? ": " : " to ",
              a === b ? "" : go(get(`e:${a}>${b}`) ? `e:${a}>${b}` : `x:${b}`, get(`x:${b}`).name),
              " ",
              node ? go(node, code(fn)) : code(fn),
              w ? `, ${w}` : "",
            ),
          ),
        )
      : "",
    n.kind === "list" ? list(go, n.inside) : "",
    n.kind === "home" ? h("details", h("summary", "Files at the top of the repo"), list(go, n.files)) : "",
    chain.length > 1 ? h("p.soft", "It sits in: ", ...chain.flatMap((x, i) => [i ? " › " : "", go(x)])) : "",
  );
}
const nodeAt = (file, line) =>
  Object.values(W.N)
    .filter(
      (x) =>
        x.file === file && ["function", "class", "module", "paper"].includes(x.kind) && x.line <= line && x.end >= line,
    )
    .sort((a, b) => a.end - a.line - (b.end - b.line))[0]?.id;
export const machinesOfScenario = (s) =>
  ["design", "open"].includes(s.state) && !["follow", "both"].includes(s.id)
    ? ["shell"]
    : s.id === "tools" || s.id === "steps"
      ? ["shell", ...new Set(W.flows.find((f) => f.id === "yes").edges.flatMap((e) => [e[0], e[1]]))]
      : s.id === "undo"
        ? ["shell", ...new Set(W.flows.find((f) => f.id === "undo").edges.flatMap((e) => [e[0], e[1]]))]
        : s.id === "pair"
          ? ["shell", ...new Set(W.flows.find((f) => f.id === "grow").edges.flatMap((e) => [e[0], e[1]]))]
          : ["shell", ...new Set(W.flows.find((f) => f.id === "request").edges.flatMap((e) => [e[0], e[1]]))];
function passes(n, go) {
  const ds = [...new Set(machinesOfScenario(n.s).map((m) => get(`x:${m}`).dept))];
  return ds.flatMap((d, i) => [i ? " › " : "", go(`D:${d}`)]);
}

function passed(n, ctx, go, step, calls) {
  if (step)
    return h(
      "div",
      twoSided(step.got, step.gives, ["Got", "Passes on"]),
      h("h4", "Did"),
      h(
        "ul.did",
        ...step.did.map(([t, ok, more]) =>
          h(
            "li",
            { class: ok === false ? "bad" : null },
            `${ok === false ? "No: " : ""}${t}${more ? `. ${more}` : ""}`,
          ),
        ),
      ),
      h(
        "details",
        h("summary", "The whole values"),
        h("div.tree", h("b", "Got"), tree(step.got.full, "", 1), h("b", "Passes on"), tree(step.gives.full, "", 1)),
      ),
      step.note ? h("p.soft", step.note) : "",
    );
  if (n.f?.got)
    return h(
      "div",
      twoSided({ what: n.f.got[0], rows: n.f.got[1] }, { what: n.f.gives[0], rows: n.f.gives[1] }, [
        "Got",
        "Passes on",
      ]),
      h("h4", "Did"),
      h("ul.did", ...n.f.did.map((t) => h("li", t))),
      h("p.soft", "By the plan. There is no program for the patch yet."),
    );
  if (n.kind === "touch")
    return h(
      "div",
      dl([
        ["Gets", h("span", ...inline(n.p.gets, go))],
        ["Sends", h("span", ...inline(n.p.sends, go))],
      ]),
      n.p.open
        ? h(
            "div",
            h("h4", "Did"),
            h("ul.plain", ...n.inside.filter((x) => x.startsWith("w:")).map((x) => h("li", go(x), ` ${get(x).says}`))),
          )
        : p(n.p.now),
    );
  if (n.kind === "scenario")
    return h(
      "div",
      ...n.s.acts
        .filter((a) => a.says || a.answer)
        .map((a) =>
          h(
            "div.act",
            h(
              "b",
              `${cap(a.who ?? "homie")}, ${a.at === "tool" ? "at the tool server" : a.at === "phone" ? "on the phone" : `at the ${a.at} patch`}`,
            ),
            dl([
              ["Got", a.says ? `“${a.says}”` : null],
              ["Gives back", a.answer ? `“${a.answer}”` : a.shown ? `Shown: ${a.shown}` : "nothing"],
            ]),
          ),
        ),
      h("ul", ...n.s.tells.map((t) => h("li", t))),
    );
  if (!calls.length) return p("The request that is playing doesn't use this connection.");
  return h(
    "div",
    p(
      `${calls.length === 1 ? "Once" : `${calls.length} times`} in this request${ctx.runName ? `, ${ctx.runName}` : ""}.`,
    ),
    ...calls.slice(0, 8).map((c, i) =>
      h(
        "details",
        { open: i === 0 || null },
        h(
          "summary",
          n.kind === "wire" || n.kind === "class" || n.kind === "module" || n.kind === "machine"
            ? `${c.fn}`
            : `Call ${i + 1}`,
        ),
        h(
          "div.tree",
          h("b", "Got"),
          tree(c.args ?? {}, "", 1),
          h("b", "Did"),
          h(
            "ul.did",
            ...kids(ctx, c)
              .slice(0, 8)
              .map((k) => {
                const id = nodeFor(k.at.split(":")[0], k.fn);
                return h("li", "Asked ", id ? go(id, k.fn) : k.fn);
              }),
            kids(ctx, c).length ? "" : h("li", "Worked it out by itself"),
          ),
          h("b", c.raised ? "Stopped with" : "Handed back"),
          c.raised
            ? p(`${c.raised.type}: ${c.raised.message ?? ""}`)
            : tree(c.result === undefined ? null : c.result, "", 1),
        ),
      ),
    ),
    calls.length > 8 ? h("p.soft", `${calls.length - 8} more calls like these.`) : "",
  );
}
const kids = (ctx, c) => ctx.allCalls().filter((k) => k.parent === c.n);

function contractOf(n, go, ctx) {
  if (n.kind === "contract") {
    const C = W.contracts.find((c) => c.format === n.name);
    return {
      count: C.fields.length,
      build: () =>
        h(
          "div",
          h(
            "table",
            h("thead", h("tr", ...["Field", "Type", "Means"].map((x) => h("th", x)))),
            h(
              "tbody",
              ...C.fields.map((f) =>
                h(
                  "tr",
                  h("td", go(`${n.id}~${f.path}`, code(f.path)), f.required ? "" : h("small", " may be left out")),
                  h("td", String(f.type)),
                  h("td", f.meaning),
                ),
              ),
            ),
          ),
          n.cls ? p("In the code it is ", go(n.cls), ".") : "",
        ),
    };
  }
  if (n.kind === "function" || n.kind === "test")
    return {
      count: n.args?.length,
      build: () =>
        h(
          "div",
          h("h4", "Goes in"),
          n.args?.length
            ? dl(n.args.map((a) => [a.n, h("span", typed(a.t || "anything", go), a.d ? h("small", ` or ${a.d}`) : "")]))
            : p("Nothing."),
          h("h4", "Comes out"),
          p(n.gives ? typed(n.gives, go) : "Not written down."),
          n.raises?.length
            ? h(
                "div",
                h("h4", "Or it stops with"),
                h("ul.plain", ...n.raises.map(([a]) => h("li", get(a) ? go(a) : code(a)))),
              )
            : "",
        ),
    };
  if (n.fields?.length)
    return {
      count: n.fields.length,
      build: () => dl(n.fields.map((x) => [x.n, h("span", typed(x.t, go), x.d ? h("small", ` = ${x.d}`) : "")])),
    };
  if (n.kind === "machine") {
    const pub = fnsIn(n.id).filter(
      (f) => !f.name.startsWith("_") && (f.callers ?? []).some((c) => machineOf(c) !== n.id),
    );
    const fm = Object.values(W.N).filter(
      (k) =>
        k.kind === "contract" &&
        {
          receptionist: 1,
          checker: 1,
          announcer: /answer/.test(k.name),
          wordsmith: /answer/.test(k.name),
          desk: /approval|answer/.test(k.name),
          librarian: /item/.test(k.name),
          shell: 1,
          installer: /item/.test(k.name),
        }[n.m.id],
    );
    return {
      count: pub.length + fm.length || null,
      build:
        pub.length + fm.length
          ? () =>
              h(
                "div",
                fm.length
                  ? h(
                      "div",
                      h("h4", "Messages"),
                      list(
                        go,
                        fm.map((x) => x.id),
                      ),
                    )
                  : "",
                pub.length
                  ? h(
                      "div",
                      h("h4", "What others may ask it"),
                      h(
                        "ul.plain",
                        ...pub.map((f) =>
                          h(
                            "li",
                            go(f.id, short(f)),
                            h(
                              "span",
                              ` takes ${(f.args ?? []).map((a) => a.n).join(", ") || "nothing"}${f.gives ? `, gives ${f.gives}` : ""}`,
                            ),
                          ),
                        ),
                      ),
                    )
                  : "",
              )
          : null,
      why: "None yet.",
    };
  }
  if (n.kind === "wire")
    return {
      count: n.w.calls.length,
      build: () =>
        h(
          "ul.plain",
          ...n.w.calls.map((c) => {
            const x = c.node ?? nodeFor(c.file, c.fn),
              q = x && get(x);
            return h(
              "li",
              x ? go(x, code(c.fn)) : code(c.fn),
              h(
                "small",
                q?.kind === "function"
                  ? `(${(q.args ?? []).map((a) => `${a.n}: ${a.t}`).join(", ")})${q.gives ? ` gives ${q.gives}` : ""}`
                  : (c.sig ?? ""),
              ),
            );
          }),
        ),
    };
  if (n.kind === "field") return { count: null, build: () => p("Part of ", go(n.parent), ".") };
  if (n.kind === "class" && n.port) return { count: n.inside.length, build: () => list(go, n.inside) };
  if (n.kind === "folder") {
    const c = n.may ?? [],
      u = n.used ?? [];
    return {
      count: c.length + u.length,
      build:
        c.length + u.length
          ? () =>
              dl([
                ["May use", h("span", ...c.flatMap((x, i) => [i ? ", " : "", get(`f:${x}`) ? go(`f:${x}`, x) : x]))],
                ["Used by", h("span", ...u.flatMap((x, i) => [i ? ", " : "", get(`f:${x}`) ? go(`f:${x}`, x) : x]))],
              ])
          : null,
      why: "None written in its spec.",
    };
  }
  if (n.kind === "dept") {
    const f = foldersOf(n),
      c = [...new Set(f.flatMap((x) => x.may ?? []))],
      dep = [...new Set(c.map((x) => get(`f:${x}`)?.dept).filter((d) => d && d !== n.dept))];
    return {
      count: dep.length,
      build: dep.length
        ? () =>
            h(
              "div",
              p("The specs of its folders let it use:"),
              h(
                "ul.plain",
                ...dep.map((d) =>
                  h("li", go(`D:${d}`), h("small", ` ${c.filter((x) => get(`f:${x}`)?.dept === d).join(", ")}`)),
                ),
              ),
            )
        : null,
      why: "Its specs name no other department that it may use.",
    };
  }
  if (n.kind === "touch")
    return {
      count: 2,
      build: () =>
        dl([
          ["Sends", h("span", ...inline(n.p.sends, go))],
          ["Gets", h("span", ...inline(n.p.gets, go))],
        ]),
    };
  if (n.kind === "table")
    return { count: null, build: () => lazy(async () => codeView(n.file, { from: n.line, to: n.end })) };
  return { count: null, build: null, why: "None. Nothing is handed over here." };
}
const typed = (t, go) => {
  const out = [];
  let r = t,
    m;
  while ((m = /[A-Z]\w+/.exec(r))) {
    if (m.index) out.push(r.slice(0, m.index));
    const hit = (W.byName.get(m[0]) ?? []).find((x) => x.startsWith("c:") && !get(x).test);
    out.push(hit ? go(hit, m[0]) : m[0]);
    r = r.slice(m.index + m[0].length);
  }
  out.push(r);
  return h("code", ...out);
};

const codeOf = (n) =>
  n.f?.code
    ? "sketch"
    : n.kind === "machine"
      ? n.inside.some((x) => get(x)?.file)
        ? "files"
        : null
      : n.kind === "wire"
        ? "wire"
        : n.file && n.line && n.kind !== "gap"
          ? "lines"
          : n.kind === "contract" || n.kind === "field"
            ? "schema"
            : n.kind === "loop"
              ? "loop"
              : null;
function codePart(n, C, ctx, go) {
  if (C === "sketch")
    return h(
      "div",
      h("p.warn", "A sketch of ours. It isn't in the repo and was never compiled."),
      h("pre", { tabindex: "0" }, n.f.code),
    );
  if (C === "files")
    return h(
      "div",
      p("Its code, file by file."),
      ...[...new Set(n.inside.map((x) => get(x)?.file).filter((f) => f))].map((f) =>
        h(
          "details",
          h("summary", f),
          lazy(() => codeOf2(f, 1, Infinity, ctx)),
          get(`m:${f}`) ? p(go(`m:${f}`, "Open this file")) : "",
        ),
      ),
    );
  if (C === "wire")
    return h(
      "div",
      ...n.w.calls.map((c) => {
        const x = get(c.node ?? nodeFor(c.file, c.fn));
        return x
          ? h(
              "details",
              h("summary", short(x)),
              lazy(() => codeOf2(x.file, x.line, x.end, ctx)),
            )
          : "";
      }),
    );
  if (C === "schema")
    return lazy(async () => {
      const t = await source(n.schema ?? n.file);
      return h("pre", { tabindex: "0" }, t);
    });
  if (C === "loop") {
    const x = get(n.code);
    return h(
      "div",
      lazy(() => codeOf2(x.file, x.line, x.end, ctx)),
      p(go(x.id, "Open it")),
    );
  }
  return h(
    "div",
    ctx.linesOf(n.file).size ? h("p.soft", "Lines that ran in this request are marked.") : "",
    lazy(() => codeOf2(n.file, n.line, n.end, ctx, go)),
    p(
      h("a", { href: github(n.file, n.line, n.end), target: "_blank", rel: "noopener" }, "The same lines on GitHub"),
      n.kind !== "module" && get(`m:${n.file}`) ? h("span", " · ", go(`m:${n.file}`, "The whole file")) : "",
    ),
    n.calls?.length
      ? h(
          "p.soft",
          "Named here: ",
          ...[...new Set(n.calls.map(([a]) => a))].slice(0, 12).flatMap((x, i) => [i ? ", " : "", go(x)]),
        )
      : "",
  );
}
async function codeOf2(file, from, to, ctx) {
  const t = await source(file);
  if (t === undefined)
    return p(
      "This file isn't in the page. ",
      h("a", { href: github(file), target: "_blank", rel: "noopener" }, "Read it on GitHub"),
    );
  if (!file.endsWith(".py")) {
    const L = t.split("\n");
    return h(
      "div.code",
      { tabindex: "0" },
      ...L.slice(from - 1, Math.min(L.length, to, from + 400)).map((l, i) =>
        h("div", h("i", String(from + i)), h("span", l)),
      ),
    );
  }
  return codeView(file, { from, to, ran: ctx.linesOf(file), text: t });
}
const specsOf = (n) => {
  if (n.kind === "paper") return [n.file];
  if (n.kind === "home")
    return ["README.md", "CONSTITUTION.md", "SPEC.md"].filter((f) => get(`p:${f}`) || f === "SPEC.md");
  if (n.kind === "touch") return n.p.papers.filter((f) => f.endsWith(".md"));
  if (n.kind === "part") return ["patch/parts/SPEC.md"].filter((f) => get(`p:${f}`));
  if (n.kind === "firmware")
    return [...new Set([n.f.rule[2], `patch/${n.f.module}/SPEC.md`])].filter((f) => get(`p:${f}`));
  if (n.kind === "dept")
    return foldersOf(n)
      .map((f) => f.spec)
      .filter(Boolean);
  if (n.kind === "machine")
    return [
      ...new Set([
        ...foldersOf(n).map((f) => f.spec),
        ...n.inside.filter((x) => x.startsWith("p:") || x.startsWith("f:")).map((x) => get(x).spec ?? get(x).file),
      ]),
    ].filter(Boolean);
  if (n.kind === "wire") return [...new Set([n.w.from, n.w.to].flatMap((m) => specsOf(get(`x:${m}`))))];
  if (n.kind === "loop") return ["harness/runner/SPEC.md"];
  return n.spec ? [n.spec] : [];
};
const outdated = (n) => {
  const f = specsOf(n);
  return f.some((x) => /planner|delivery/.test(x))
    ? h("p.warn", "This paper is a little behind the code: some of what it calls planned already works.")
    : "";
};

function errors(n, facts, go, ctx, add) {
  if (n.f?.wrong)
    return add("Errors", n.f.wrong.length, () =>
      h("ul.plain", ...n.f.wrong.map(([a, b, c, d]) => h("li", h("b", a), ` ${b}: ${low(c)}. You notice: ${low(d)}.`))),
    );
  if (n.kind === "touch") return add("Errors", 1, () => dl([["When the line breaks", n.p.off]]));
  if (n.kind === "loop")
    return add("Errors", 4, () =>
      dl([
        ["The engine breaks, or takes more than 30 seconds", "The job ends as failed. What it cost is still counted."],
        ["A limit is reached", "The job ends. What was done stays done, and you hear that a limit was reached."],
        [
          "A tool may or may not have worked",
          "The step is marked uncertain and never repeated. You hear that homie isn't sure.",
        ],
        [
          "homie stops in the middle",
          "The job was saved before each step. When the same request comes again, it goes on from there.",
        ],
      ]),
    );
  if (n.kind === "contract")
    return add("Errors", FACTS.check.errors.length, () =>
      h(
        "ul.plain",
        ...FACTS.check.errors.map(([a, b, x, , y]) =>
          h("li", h("b", a), ` ${cap(b)} catches it: ${low(x)}. You hear: ${y}`),
        ),
      ),
    );
  const R = collect(n, "raises"),
    K = collect(n, "catches"),
    F = facts?.errors ?? [],
    name = (a) => (get(a) ? go(a) : code(a)),
    used = n.error
      ? [...(n.raised ?? []).map((x) => ["Raised in", x]), ...(n.caught ?? []).map((x) => ["Caught in", x])]
      : [],
    c = F.length || R.length + K.length + used.length;
  if (n.kind === "wire") {
    const t = get(`x:${n.w.to}`),
      e = FACTS[STEP_OF[n.w.to]?.[0]]?.errors ?? [];
    return add(
      "Errors",
      e.length,
      e.length
        ? () =>
            h(
              "div",
              p(`What happens if ${t.name === "Records" ? "records" : `the ${low(t.name)}`} fails:`),
              h(
                "ul.plain",
                ...e.map(([a, b, x, d, y]) =>
                  h("li", h("b", a), ` ${cap(b)} catches it. It becomes: ${low(x)}. You hear: ${y}`),
                ),
              ),
            )
        : null,
      "None noted for this connection. Open the machine it leads to.",
    );
  }
  add(
    "Errors",
    c,
    c
      ? () =>
          h(
            "div",
            F.length
              ? h(
                  "div",
                  ...F.map(([a, b, x, d, e, v, r]) =>
                    h(
                      "details",
                      h("summary", h(`i.dot.${v}`), a),
                      dl([
                        ["Who catches it", cap(b)],
                        ["What it becomes", x],
                        ["The next one sees", d],
                        ["You hear", e],
                        ["homie", VERDICT[v]],
                      ]),
                      r ? btn("Watch it", () => ctx.take(r)) : "",
                    ),
                  ),
                )
              : "",
            R.length
              ? h(
                  "details",
                  { open: !F.length || null },
                  h("summary", `It can stop with (${uniq(R).length})`),
                  h(
                    "ul.plain",
                    ...uniq(R).map(([a, l, f]) =>
                      h("li", name(a), h("small", " in ", go(f, short(get(f))), `, line ${l}`)),
                    ),
                  ),
                )
              : "",
            K.length
              ? h(
                  "details",
                  { open: !F.length || null },
                  h("summary", `It catches (${uniq(K).length})`),
                  h(
                    "ul.plain",
                    ...uniq(K).map(([a, l, f]) =>
                      h("li", name(a), h("small", " in ", go(f, short(get(f))), `, line ${l}`)),
                    ),
                  ),
                )
              : "",
            used.length
              ? h(
                  "ul.plain",
                  ...used.map(([a, x]) => h("li", `${a} `, go(x, short(get(x))), h("small", ` ${get(x).file}`))),
                )
              : "",
          )
      : null,
    ["function", "class", "block", "machine", "module"].includes(n.kind)
      ? "None raised or caught here. An error from a part it asks goes straight through to its caller."
      : "None. It doesn't run.",
  );
}
const uniq = (L) => [...new Map(L.map((x) => [`${x[0]}${x[2]}`, x])).values()];
function tries(n, facts, go, add) {
  if (n.f?.tries) return add("Tries", null, () => p(n.f.tries));
  if (n.kind === "loop")
    return add("Tries", 6, () =>
      p(
        "Up to six rounds, one after the other, with no wait between them. The same action with the same value is never done twice in a job: the loop gives the engine the first result again.",
      ),
    );
  if (!["machine", "class", "function", "module", "block"].includes(n.kind))
    return add("Tries", null, null, "None. It doesn't run.");
  const L = n.kind === "block" ? (n.b.k === "loop" ? [[n.id, get(n.fn), n.b]] : []) : loopsOf(n),
    t = facts?.tries,
    C = partsOf(n, ["clock", "lock"]);
  add(
    "Tries",
    L.length || null,
    t || L.length || C.length
      ? () =>
          h(
            "div",
            t
              ? dl([
                  ["How often", t.times],
                  ["Wait between tries", t.wait],
                  ["Time limit", t.limit],
                  ["After the last try", t.after],
                ])
              : "",
            L.length
              ? h(
                  "div",
                  h("h4", "Loops in it"),
                  h(
                    "ul.plain",
                    ...L.map(([id, f, b]) => h("li", go(id, cap(b.t)), h("small", ` in ${short(f)}, line ${b.l[0]}`))),
                  ),
                )
              : "",
            C.length
              ? h(
                  "div",
                  h("h4", "Locks and time limits"),
                  h(
                    "ul.plain",
                    ...C.map(([id, f, b]) =>
                      h(
                        "li",
                        go(id, b.k === "lock" ? "Waits for its turn" : "Time limit"),
                        h("small", ` ${b.t}, in ${short(f)}, line ${b.l[0]}`),
                      ),
                    ),
                  ),
                )
              : "",
          )
      : null,
    "Once. There is no loop, lock or time limit of its own in it.",
  );
}
function log(n, facts, go, ctx, add) {
  const fs = fnsIn(n.id).filter((f) => f.logs?.length),
    L = facts?.log,
    e = ctx.logs?.(n.id) ?? [];
  add(
    "Log",
    e.length || fs.length || null,
    L || fs.length || e.length
      ? () =>
          h(
            "div",
            L?.audit
              ? h(
                  "div",
                  p("Written into the home's own locked file, together with the entry."),
                  ctx.audit().length
                    ? h(
                        "pre",
                        ctx
                          .audit()
                          .map(
                            (x) => `event_type  ${x.event_type}\ndetail      ${x.detail}\ncreated_at  ${x.created_at}`,
                          )
                          .join("\n\n"),
                      )
                    : p("On this route nothing changed, so no line is left."),
                )
              : L
                ? p(L.none)
                : "",
            e.length ? h("div", h("h4", "In this run"), h("pre", { tabindex: "0" }, e.join("\n"))) : "",
            L ? p(h("b", "Left out: "), L.left) : "",
            fs.length
              ? h(
                  "div",
                  h("h4", "Lines are written in"),
                  list(
                    go,
                    fs.map((f) => f.id),
                  ),
                )
              : "",
          )
      : null,
    ["function", "class", "machine", "module", "block"].includes(n.kind)
      ? "None. It writes nothing down."
      : "None. It doesn't run.",
  );
}
function talks(n, go, ctx, add) {
  if (n.kind === "machine") {
    const E = Object.entries(W.wires).filter(([, w]) => w.from === n.m.id || w.to === n.m.id),
      here = (id) => ctx.callsOf(id).length,
      line = ([id, w], o) =>
        h(
          "li",
          go(id, get(`x:${o}`).name),
          h(
            "small",
            ` ${w.calls
              .slice(0, 3)
              .map((c) => c.fn.split(".").pop())
              .join(", ")}${here(id) ? `, ${here(id)} time${here(id) > 1 ? "s" : ""} in this request` : ""}`,
          ),
          " ",
          go(`x:${o}`, "Go there"),
        );
    const out = E.filter(([, w]) => w.from === n.m.id),
      inn = E.filter(([, w]) => w.to === n.m.id);
    return add(
      "Talks to",
      E.length,
      E.length
        ? () =>
            h(
              "div",
              btn("Show them in the picture", () => ctx.neighbours(n.id)),
              out.length ? h("div", h("h4", "It asks"), h("ul.plain", ...out.map((x) => line(x, x[1].to)))) : "",
              inn.length
                ? h("div", h("h4", "It is asked by"), h("ul.plain", ...inn.map((x) => line(x, x[1].from))))
                : "",
              n.m.asks?.length
                ? h(
                    "div",
                    h("h4", "What for"),
                    h("ul", ...n.m.asks.map(([a, b]) => h("li", `${get(`x:${a}`)?.name ?? a}: ${b}`))),
                  )
                : "",
            )
        : null,
      "None yet. It isn't built.",
    );
  }
  if (n.kind === "scenario") return add("Talks to", null, () => p("It passes: ", ...passes(n, go)));
  if (["loop", "flow"].includes(n.kind)) return add("Talks to", n.inside.length, () => list(go, n.inside));
  if (n.kind === "contract") {
    const c = get(n.cls),
      L = [...(c?.callers ?? []), ...(c?.usedby ?? [])];
    return add(
      "Talks to",
      L.length,
      L.length ? () => h("div", h("h4", "Used by"), list(go, L)) : null,
      "Nothing found that uses it.",
    );
  }
  if (n.kind === "firmware") {
    const A = {
      press: ["talk", "light"],
      record: ["mic", "chip"],
      pack: ["chip"],
      send: ["chip"],
      wait: ["light"],
      receive: ["chip"],
      show: ["speaker", "light", "screen"],
      forget: ["chip"],
    }[n.f.id]
      .map((x) => `h:${n.at}.${x}`)
      .filter((x) => get(x));
    return add("Talks to", A.length, () =>
      h(
        "div",
        list(go, A),
        ["send", "receive"].includes(n.f.id) ? p("And with ", go("x:receptionist"), ", over the home's network.") : "",
      ),
    );
  }
  if (n.kind === "wire")
    return add("Talks to", 2, () =>
      h("ul.plain", h("li", go(`x:${n.w.from}`), " asks"), h("li", go(`x:${n.w.to}`), " answers")),
    );
  if (n.kind === "dept") {
    const E = Object.entries(W.wires).filter(
      ([, w]) => (get(`x:${w.from}`).dept === n.dept) !== (get(`x:${w.to}`).dept === n.dept),
    );
    return add(
      "Talks to",
      E.length,
      E.length
        ? () =>
            list(
              go,
              E.map(([id]) => id),
            )
        : null,
      "No machine of this department talks to another one yet.",
    );
  }
  const own = fnsIn(n.id),
    out =
      n.kind === "block"
        ? walk(n.b).flatMap((b) => b.go ?? [])
        : own.flatMap((f) => (f.calls ?? []).map(([a]) => a)).filter((a) => !own.some((o) => o.id === a)),
    inn = [...(n.callers ?? []), ...(n.usedby ?? []), ...own.flatMap((f) => f.callers ?? [])].filter(
      (a) => !own.some((o) => o.id === a),
    ),
    im = n.imports ?? [],
    more = [...(n.readby ?? []), ...(n.users ?? [])],
    c = new Set([...out, ...inn, ...im, ...more]).size;
  if (n.kind === "touch") {
    const d = get(`D:${n.dept}`);
    return add("Talks to", null, () =>
      h(
        "ul.plain",
        h("li", go(d.id), " is its department"),
        h(
          "li",
          go(n.id === "T:tools" ? "x:envoy" : n.id === "T:computer" ? "x:installer" : "x:receptionist"),
          " is where it meets homie",
        ),
      ),
    );
  }
  add(
    "Talks to",
    c,
    c
      ? () =>
          h(
            "div",
            out.length ? h("div", h("h4", "It uses"), list(go, out)) : "",
            inn.length ? h("div", h("h4", "It is used by"), list(go, inn)) : "",
            more.length ? h("div", h("h4", "Read or written by"), list(go, more)) : "",
            im.length ? h("div", h("h4", "It brings in"), list(go, im)) : "",
          )
      : null,
    { function: "Nobody inside homie calls it by name, and it calls nobody.", class: "Nothing found that names it." }[
      n.kind
    ] ?? "None.",
  );
}
const testsOf = (n) => {
  const F = foldersOf(n),
    rules = ["machine", "dept", "folder"].includes(n.kind)
      ? F.flatMap((f) => f.inside.filter((x) => x.startsWith("r:")))
      : (n.rules ?? (n.f?.rule ? [`r:${n.f.rule[0]}`] : [])),
    tests =
      n.kind === "rule"
        ? (n.tests ?? [])
        : ["machine", "module"].includes(n.kind)
          ? n.inside.flatMap((x) => get(x)?.tests ?? []).concat(n.tests ?? [])
          : n.kind === "block"
            ? (get(n.fn).tests ?? [])
            : n.kind === "contract"
              ? (get(n.cls)?.tests ?? [])
              : (n.tests ?? []);
  return { rules: rules.filter((r) => get(r)), tests: [...new Set(tests)] };
};
const gapsOf = (n, ctx) => {
  const ids = new Set(n.gaps ?? []);
  if (n.kind === "machine") for (const g of W.gaps.gaps) if (g.machines?.includes(n.m.id)) ids.add(`g:${g.id}`);
  if (["class", "module"].includes(n.kind))
    for (const x of n.inside)
      for (const g of [...(get(x).gaps ?? []), ...get(x).inside.flatMap((y) => get(y)?.gaps ?? [])]) ids.add(g);
  if (n.kind === "dept")
    for (const g of W.gaps.gaps) if (g.machines?.some((q) => get(`x:${q}`)?.dept === n.dept)) ids.add(`g:${g.id}`);
  const one = n.p?.gap ?? n.f?.gap ?? n.s?.gap;
  if (one) ids.add(`g:${one}`);
  if (n.kind === "loop")
    for (const g of W.gaps.gaps)
      if (g.machines?.some((q) => ["cases", "accountant", "thinker"].includes(q))) ids.add(`g:${g.id}`);
  if (n.kind === "home" || n.kind === "list") for (const g of W.gaps.gaps) ids.add(`g:${g.id}`);
  return [...ids].filter((g) => get(g));
};
