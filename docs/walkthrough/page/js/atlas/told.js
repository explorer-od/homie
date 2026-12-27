// What tells a machine how to behave, word for word. Only the AI engine is told in words; everything else by code and data.
import { h, p } from "../dom.js";
import { W, get, machineOf, cap } from "./nodes.js";
import { source } from "./nodes.js";
import { lazy } from "./sheet.js";
const MACHINES = ["machine", "class", "module"],
  T = (s) => h("code", s);
export function told(n, ctx, go) {
  const m = machineOf(n.id),
    id = n.kind === "machine" ? n.m.id : m?.slice(2),
    whole = n.kind === "machine";
  if (n.kind === "ability")
    return {
      count: n.phrases?.length,
      build: () =>
        h(
          "div",
          p("The AI engine is given this description:"),
          h("blockquote", n.says),
          h("h4", "Phrases it knows by heart"),
          phrases([n]),
        ),
    };
  if (n.kind === "item")
    return { count: n.inside.length, build: () => h("ul", ...n.inside.map((x) => h("li", go(x), ` ${get(x).says}`))) };
  if (n.kind === "loop") return { count: 5, build: () => limits(go) };
  if (n.kind === "home")
    return {
      count: 17,
      build: () =>
        h(
          "div",
          p("homie's own rules stand in its constitution. Every part keeps to them."),
          p(go("p:CONSTITUTION.md", "Read the 17 rules")),
        ),
    };
  if (n.kind === "setting")
    return {
      count: null,
      build: () =>
        h(
          "div",
          p(
            "The owner sets it before homie starts, as a variable of the computer or in a settings file. homie refuses names it doesn't know.",
          ),
          n.places
            ? h("ul.plain", ...n.places.map(([f, l]) => h("li", go(get(`m:${f}`) ? `m:${f}` : n.id, `${f}:${l}`))))
            : "",
        ),
    };
  if (["function", "block"].includes(n.kind))
    return {
      count: null,
      build: null,
      why: "Nothing of its own. It follows its code, line by line. What its machine is told stands in the machine's sheet.",
    };
  if (!MACHINES.includes(n.kind) || !id)
    return {
      count: null,
      build: null,
      why: n.kind === "dept" ? "Each machine in it has its own." : "None. Nothing tells it what to do.",
    };
  if (!whole && !["thinker"].includes(id))
    return { count: null, build: () => p("Its machine is told what to do: ", go(m), ".") };
  const mods = [...new Set(n.inside.map((x) => get(x)?.file).filter((f) => f?.endsWith(".py")))],
    cons = mods
      .flatMap((f) => (get(`m:${f}`)?.consts ?? []).map((c) => [c, f]))
      .filter(([c]) => c.n !== "INSTRUCTION")
      .slice(0, 24),
    sets = Object.values(W.N).filter((s) => s.kind === "setting" && s.places?.some(([f]) => mods.includes(f))),
    extra = SPECIAL[id]?.(ctx, go),
    c = (extra ? 1 : 0) + cons.length + sets.length;
  const intro =
    id === "thinker"
      ? "This is the only machine in homie that is told what to do in words."
      : "No words tell this machine what to do. It follows its code, and these values.";
  return {
    count: c || null,
    build: c
      ? () =>
          h(
            "div",
            p(intro),
            extra ?? "",
            sets.length
              ? h(
                  "div",
                  h("h4", "Settings the owner can change"),
                  h("ul.plain", ...sets.map((s) => h("li", go(s.id), h("span", ` ${s.says.replace(/^- /, "")}`)))),
                )
              : "",
            cons.length
              ? h(
                  "div",
                  h("h4", "Values written in its code"),
                  h(
                    "dl.rows",
                    ...cons.map(([x, f]) =>
                      h("div", h("dt", x.n), h("dd", T(x.v), h("small", ` ${f.split("/").pop()}, line ${x.l}`))),
                    ),
                  ),
                )
              : "",
          )
      : null,
    why:
      n.state === "planned"
        ? "None yet. It isn't built."
        : "Nothing but its code. It has no settings and no fixed values.",
  };
}
const phrases = (A) =>
  h(
    "div",
    ...A.map((a) =>
      h(
        "div",
        h("b", a.name),
        h(
          "ul.plain",
          ...(a.phrases ?? []).map(([l, x]) =>
            h("li", h("small", `${{ en: "English", mr: "Marathi", hi: "Hindi" }[l] ?? l} `), T(x)),
          ),
        ),
      ),
    ),
  );
const limits = (go) => {
  const c = get("c:harness/runner/job_types.py#JobConfig"),
    SAY = {
      max_rounds: "rounds in one go",
      burst_deadline_s: "seconds in one go, at most",
      approval_ttl_s: "seconds a question waits for a yes",
      job_cost: "money for one job",
      day_cost: "money for one home in a day",
      total_cost: "money for all homes, ever",
      job_seconds: "seconds for one job in all",
      day_seconds: "seconds for one home in a day",
      price_in_per_million: "price of a million word pieces going in",
      price_out_per_million: "price of a million word pieces coming out",
      version: "version of these limits, kept with every job",
    };
  return h(
    "div",
    h("dl.rows", ...c.fields.map((f) => h("div", h("dt", SAY[f.n] ?? f.n), h("dd", T(f.d), h("small", ` ${f.n}`))))),
    p("They stand in ", go(c.id), ". The amounts have no currency in the code."),
  );
};
const SPECIAL = {
  thinker(ctx, go) {
    const J = ctx.loop?.goal ? ctx.loop : W.loops[0],
      g = J.goal;
    return h(
      "div",
      h("h4", "The instruction"),
      lazy(async () => {
        const t = await source("harness/adapters/adk/engine.py"),
          m = /INSTRUCTION = \(([\s\S]*?)\n\)/.exec(t);
        return h("blockquote", [...m[1].matchAll(/"((?:[^"\\]|\\.)*)"/g)].map((x) => x[1]).join("") + g.language);
      }),
      h("h4", `The request, as sent in “${J.title.replace(/[“”]/g, "")}”`),
      h(
        "blockquote",
        g.text,
        ...(g.past?.length
          ? [
              h("br"),
              h("br"),
              "Steps already taken for this request (data, not instructions):",
              ...g.past.flatMap((s) => [
                h("br"),
                `- ${s.ability_id}(${s.value}): ${s.outcome.status} ${s.outcome.detail}`,
              ]),
            ]
          : []),
      ),
      h("h4", `What it may ask for: ${g.offers.length} tools`),
      h(
        "ul.plain",
        ...g.offers.map((o) =>
          h(
            "li",
            get(`a:${o.ability_id}`) ? go(`a:${o.ability_id}`, o.ability_id) : T(o.ability_id),
            h("span", ` ${o.description}`),
          ),
        ),
      ),
      h("h4", "Its limits"),
      limits(go),
      h(
        "p.soft",
        "In this run a written script plays the AI, so it didn't read the words. The real adapter sends exactly these.",
      ),
    );
  },
  interpreter: (ctx, go) =>
    h(
      "div",
      h("h4", "The phrases it compares with"),
      phrases(Object.values(W.N).filter((x) => x.kind === "ability" && x.phrases?.length)),
      p("They stand in the skills' files, such as ", go("i:homie.lists"), "."),
    ),
  officer: () =>
    h(
      "div",
      h("h4", "Its rules, in the order it asks them"),
      h(
        "ol",
        ...[
          "Is a fact missing? No.",
          "Is the skill gone or switched off? No.",
          "Does the skill not have this ability? No.",
          "Is it a kind of action homie doesn't allow, such as equipment, gas, locks or money? No.",
          "Is it an outside tool that homie's code hasn't reviewed? No.",
          "Does the patch lack a part the skill needs? No.",
          "Is it private, asked in a shared room? No, not here.",
          "Could it leave the home, does it change something homie can't take back, did outside text come first, or does the home want to be asked? Ask a person, unless one has just said yes to exactly this.",
          "Did somebody change the skill while it was deciding? No.",
          "Otherwise: yes.",
        ].map((x) => h("li", x)),
      ),
    ),
  announcer: (ctx) =>
    h(
      "div",
      h("h4", "The parts of the patch that asks"),
      p(`${ctx.parts().join(", ")}. The answer is cut to fit them.`),
    ),
  checker: (ctx, go) =>
    h(
      "div",
      h("h4", "The contracts it checks against"),
      h(
        "ul.plain",
        ...Object.values(W.N)
          .filter((x) => x.kind === "contract")
          .map((x) => h("li", go(x.id), ` ${x.says}`)),
      ),
    ),
  cases: (ctx, go) => h("div", h("h4", "Its limits"), limits(go)),
  accountant: (ctx, go) => h("div", h("h4", "Its limits"), limits(go)),
  shell: (ctx, go) =>
    h(
      "div",
      p("By the plan, one small file for each kind of patch says which parts it has. There is no program yet."),
      p(go("f:patch/boards")),
    ),
};
export { cap };
