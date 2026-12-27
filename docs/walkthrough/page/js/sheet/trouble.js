// What can go wrong in a part: the errors in its code, the routes that stop there, its loops, and its log lines.
import { h, p, btn } from "../dom.js";
import { ENDS, ROUTES } from "../data.js";
import { MACHINE_OF, get, low } from "../atlas/nodes.js";
import { code, dl, list, short, tag } from "./bits.js";
import { everything, functionsIn, innerOf } from "./holds.js";

const RUNS = ["machine", "class", "function", "module", "block"];
const section = (title, body) => h("div", h("h4", title), body);

// The routes of “Shampoo is over” that take another way at this machine.
const routesAt = (machine) => ROUTES.filter((r) => r.at && MACHINE_OF[r.at] === machine);
const routeList = (routes, ctx) =>
  routes.map((r) =>
    h(
      "details",
      h("summary", tag({ ok: "ok", part: "part", bad: "faulty", plan: "plan" }[r.verdict]), ` ${r.name}`),
      dl([
        ["What happens", r.why],
        ["You hear", r.end.hears],
        ["On the list", r.end.list],
      ]),
      btn("Watch it", () => ctx.take(r.id)),
    ),
  );

// Errors that the code raises or catches, each with its place.
function errorsIn(n, kind) {
  const key = { raise: "raises", catch: "catches" }[kind];
  const found =
    n.kind === "block"
      ? everything(n.b)
          .filter(([b]) => b.k === kind)
          .map(([b]) => [b.go?.[0] ?? b.t, b.l[0], n.fn])
      : functionsIn(n.id).flatMap((f) => (f[key] ?? []).map(([name, line]) => [name, line, f.id]));
  return [...new Map(found.map((x) => [`${x[0]}${x[2]}`, x])).values()];
}
const places = (title, found, go) =>
  found.length
    ? section(
        `${title} (${found.length})`,
        h(
          "ul.plain",
          ...found.map(([name, line, fn]) =>
            h("li", get(name) ? go(name) : code(name), h("small", " in ", go(fn, short(get(fn))), `, line ${line}`)),
          ),
        ),
      )
    : "";

const SPECIAL = {
  firmware: (n) => ({
    count: n.f.wrong.length,
    build: () =>
      h("ul.plain", ...n.f.wrong.map(([a, b, c, d]) => h("li", h("b", a), ` ${b}: ${low(c)}. You notice: ${low(d)}.`))),
  }),
  touch: (n) => ({ count: 1, build: () => dl([["When the line breaks", n.p.says.off[0]]]) }),
  loop: () => ({ count: ENDS.length, build: () => dl(ENDS.map(([name, when]) => [name, when])) }),
  contract: (n, ctx) => {
    const routes = routesAt("contracts");
    return { count: routes.length, build: () => h("div", ...routeList(routes, ctx)) };
  },
  wire: (n, ctx) => {
    const routes = routesAt(n.w.to);
    return routes.length
      ? { count: routes.length, build: () => h("div", p("What can happen at the other end:"), ...routeList(routes, ctx)) }
      : { why: "No recorded route goes wrong at its other end. Open the machine it leads to." };
  },
};
export function errors(n, ctx, go) {
  if (SPECIAL[n.kind] && (n.kind !== "firmware" || n.f.wrong.length)) return SPECIAL[n.kind](n, ctx);
  const routes = n.kind === "machine" ? routesAt(n.m.id) : [];
  const raised = errorsIn(n, "raise");
  const caught = errorsIn(n, "catch");
  const used = n.error ? [...(n.raised ?? []), ...(n.caught ?? [])] : [];
  const count = routes.length + raised.length + caught.length + used.length;
  if (!count)
    return {
      why: RUNS.includes(n.kind)
        ? "None raised or caught here. An error from a part it asks goes straight through to its caller."
        : "None. It doesn't run.",
    };
  return {
    count,
    build: () =>
      h(
        "div",
        routes.length ? h("div", h("h4", `Routes that turn here (${routes.length})`), ...routeList(routes, ctx)) : "",
        places("It can stop with", raised, go),
        places("It catches", caught, go),
        used.length ? section("Raised or caught in", list(go, used)) : "",
      ),
  };
}

export function tries(n, go) {
  if (n.f?.tries) return { build: () => p(n.f.tries) };
  if (!RUNS.includes(n.kind) && n.kind !== "loop") return { why: "None. It doesn't run." };
  const whole = n.kind === "loop" ? get("x:jobs") : n;
  const loops = n.kind === "block" && n.b.k === "loop" ? [{ id: n.id, f: get(n.fn), block: n.b }] : innerOf(whole, ["loop"]);
  const waits = innerOf(whole, ["clock", "lock"]);
  if (!loops.length && !waits.length) return { why: "Once. There is no loop, lock or time limit of its own in it." };
  const rows = (found, name) =>
    h("ul.plain", ...found.map(({ id, f, block }) => h("li", go(id, name(id, block)), h("small", ` in ${short(f)}, line ${block.l[0]}`))));
  return {
    count: loops.length || null,
    build: () =>
      h(
        "div",
        loops.length ? section("Loops in it", rows(loops, (id) => get(id).name)) : "",
        waits.length
          ? section("Locks and time limits", rows(waits, (id, b) => `${b.k === "lock" ? "Waits for its turn" : "Time limit"}: ${b.t}`))
          : "",
      ),
  };
}

export function log(n, ctx, go) {
  if (!RUNS.includes(n.kind)) return { why: "None. It doesn't run." };
  const writers = functionsIn(n.id).filter((f) => f.logs?.length);
  const lines = ctx.logs(n.id);
  const audit = ["x:store", "x:records"].includes(n.id) ? ctx.audit() : [];
  if (!writers.length && !lines.length && !audit.length) return { why: "None. It writes nothing down." };
  const entry = (x) => `event_type  ${x.event_type}\ndetail      ${x.detail}\ncreated_at  ${x.created_at}`;
  return {
    count: lines.length + audit.length || writers.length,
    build: () =>
      h(
        "div",
        audit.length ? section("Kept in the home's own file, in this run", h("pre", audit.map(entry).join("\n\n"))) : "",
        lines.length ? section("Written for the developer, in this run", h("pre", { tabindex: "0" }, lines.join("\n"))) : "",
        writers.length ? section("Lines are written in", list(go, writers.map((f) => f.id))) : "",
      ),
  };
}
