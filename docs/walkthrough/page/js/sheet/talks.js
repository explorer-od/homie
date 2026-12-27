// Who a part works with.
import { h, p, btn } from "../dom.js";
import { W, get } from "../atlas/nodes.js";
import { ACTIVE } from "../plant/device.js";
import { list, many } from "./bits.js";
import { everything, functionsIn } from "./holds.js";

const section = (title, body) => h("div", h("h4", title), body);
const wires = (of) => Object.entries(W.wires).filter(([, w]) => of(w));

function machine(n, ctx, go) {
  const { id } = n.m;
  const found = wires((w) => w.from === id || w.to === id);
  if (!found.length) return { why: "None yet. It isn't built." };
  const line = ([wire, w], other) => {
    const names = w.calls.slice(0, 3).map((c) => c.fn.split(".").pop());
    const used = ctx.callsOf(wire).length;
    const now = used ? `, ${many(used, "time")} in this request` : "";
    return h("li", go(wire, get(`x:${other}`).name), h("small", ` ${names.join(", ")}${now}`), " ", go(`x:${other}`, "Go there"));
  };
  const [out, back] = [found.filter(([, w]) => w.from === id), found.filter(([, w]) => w.to === id)];
  return {
    count: found.length,
    build: () =>
      h(
        "div",
        btn("Show them in the picture", () => ctx.neighbours(n.id)),
        out.length ? section("It asks", h("ul.plain", ...out.map((x) => line(x, x[1].to)))) : "",
        back.length ? section("It is asked by", h("ul.plain", ...back.map((x) => line(x, x[1].from)))) : "",
      ),
  };
}

const DOOR = { tools: "x:mcp", computer: "x:setup" };
const listed = (go, ids, why) => (ids.length ? { count: ids.length, build: () => list(go, ids) } : { why });
const MAKE = {
  machine,
  scenario: (n, ctx, go) => ({ build: () => p("It uses the patch, ", go("x:patch"), ", and what its request passes inside.") }),
  loop: (n, ctx, go) => listed(go, n.inside),
  flow: (n, ctx, go) => listed(go, n.inside),
  contract: (n, ctx, go) => {
    const cls = get(n.cls);
    return listed(go, [...(cls?.callers ?? []), ...(cls?.usedby ?? [])], "Nothing found that uses it.");
  },
  firmware: (n, ctx, go) => {
    const parts = ACTIVE[n.f.id].map((x) => `h:${n.at}.${x}`).filter(get);
    const network = ["send", "receive"].includes(n.f.id) ? p("And with ", go("x:web"), ", over the home's network.") : "";
    return { count: parts.length, build: () => h("div", list(go, parts), network) };
  },
  wire: (n, ctx, go) => ({
    count: 2,
    build: () => h("ul.plain", h("li", go(`x:${n.w.from}`), " asks"), h("li", go(`x:${n.w.to}`), " answers")),
  }),
  dept: (n, ctx, go) => {
    const mine = (id) => get(`x:${id}`).dept === n.dept;
    const ids = wires((w) => mine(w.from) !== mine(w.to)).map(([id]) => id);
    return listed(go, ids, "No machine of this department is connected to another one yet.");
  },
  touch: (n, ctx, go) => ({
    build: () =>
      h(
        "ul.plain",
        h("li", go(`D:${n.dept}`), " is its department"),
        h("li", go(DOOR[n.p.id] ?? "x:web"), " is where it meets homie"),
      ),
  }),
};

export function talks(n, ctx, go) {
  if (MAKE[n.kind]) return MAKE[n.kind](n, ctx, go);
  const own = functionsIn(n.id);
  const others = (ids) => [...new Set(ids)].filter((id) => !own.some((o) => o.id === id));
  const uses =
    n.kind === "block"
      ? everything(n.b).flatMap(([b]) => b.go ?? [])
      : others(own.flatMap((f) => (f.calls ?? []).map(([id]) => id)));
  const usedBy = others([...(n.callers ?? []), ...(n.usedby ?? []), ...own.flatMap((f) => f.callers ?? [])]);
  const groups = [
    ["It uses", uses],
    ["It is used by", usedBy],
    ["Read or written by", [...(n.readby ?? []), ...(n.users ?? [])]],
    ["It brings in", n.imports ?? []],
  ].filter(([, ids]) => ids.length);
  const count = new Set(groups.flatMap(([, ids]) => ids)).size;
  if (count) return { count, build: () => h("div", ...groups.map(([title, ids]) => section(title, list(go, ids)))) };
  const none = { function: "No other part of homie calls it by name, and it calls none.", class: "Nothing found that names it." };
  return { why: none[n.kind] ?? "None." };
}
