// What goes in and out of a part: the fields of a message, the arguments of a function, who may use a folder.
import { h, p } from "../dom.js";
import { W, get, machineOf, nodeFor } from "../atlas/nodes.js";
import { codeView } from "../code.js";
import { between, code, dl, lazy, list, short, typed } from "./bits.js";
import { foldersOf, functionsIn } from "./holds.js";

const MESSAGES = {
  web: /./,
  contracts: /./,
  patch: /./,
  delivery: /answer/,
  answers: /answer/,
  desk: /approval|answer/,
  registry: /item/,
  setup: /item/,
};
const part = (count, build) => ({ count, build });

function message(n, go) {
  const { fields } = W.contracts.find((c) => c.format === n.name);
  const row = (f) =>
    h(
      "tr",
      h("td", go(`${n.id}~${f.path}`, code(f.path)), f.required ? "" : h("small", " may be left out")),
      h("td", String(f.type)),
      h("td", f.meaning),
    );
  const head = h("thead", h("tr", ...["Field", "Type", "Means"].map((name) => h("th", name))));
  return part(fields.length, () =>
    h("div", h("table", head, h("tbody", ...fields.map(row))), n.cls ? p("In the code it is ", go(n.cls), ".") : ""),
  );
}

const callable = (n, go) =>
  part(n.args?.length, () =>
    h(
      "div",
      h("h4", "Goes in"),
      n.args?.length
        ? dl(n.args.map((a) => [a.n, h("span", typed(a.t || "anything", go), a.d ? h("small", ` or ${a.d}`) : "")]))
        : p("Nothing."),
      h("h4", "Comes out"),
      p(n.gives ? typed(n.gives, go) : "Not written down."),
      n.raises?.length ? h("h4", "Or it stops with") : "",
      n.raises?.length ? h("ul.plain", ...n.raises.map(([a]) => h("li", get(a) ? go(a) : code(a)))) : "",
    ),
  );

function machine(n, go) {
  const asked = functionsIn(n.id)
    .filter((f) => !f.name.startsWith("_"))
    .filter((f) => (f.callers ?? []).some((c) => machineOf(c) !== n.id));
  const messages = Object.values(W.N).filter((k) => k.kind === "contract" && MESSAGES[n.m.id]?.test(k.name));
  const says = (f) => ` takes ${(f.args ?? []).map((a) => a.n).join(", ") || "nothing"}${f.gives ? `, gives ${f.gives}` : ""}`;
  if (!asked.length && !messages.length) return { why: "None yet." };
  return part(asked.length + messages.length, () =>
    h(
      "div",
      messages.length ? h("div", h("h4", "Messages"), list(go, messages.map((k) => k.id))) : "",
      asked.length ? h("h4", "What others may ask it") : "",
      h("ul.plain", ...asked.map((f) => h("li", go(f.id, short(f)), h("span", says(f))))),
    ),
  );
}

const wire = (n, go) =>
  part(n.w.calls.length, () =>
    h(
      "ul.plain",
      ...n.w.calls.map((call) => {
        const id = call.node ?? nodeFor(call.file, call.fn);
        const f = id && get(id);
        const signature =
          f?.kind === "function"
            ? `(${(f.args ?? []).map((a) => `${a.n}: ${a.t}`).join(", ")})${f.gives ? ` gives ${f.gives}` : ""}`
            : (call.sig ?? "");
        return h("li", id ? go(id, code(call.fn)) : code(call.fn), h("small", signature));
      }),
    ),
  );

function folder(n, go) {
  const names = (paths) => h("span", ...between(paths.map((x) => (get(`f:${x}`) ? go(`f:${x}`, x) : x)), ", "));
  const [may, used] = [n.may ?? [], n.used ?? []];
  if (!may.length && !used.length) return { why: "None written in its spec." };
  return part(may.length + used.length, () =>
    dl([
      ["May use", names(may)],
      ["Used by", names(used)],
    ]),
  );
}

function department(n, go) {
  const may = [...new Set(foldersOf(n).flatMap((x) => x.may ?? []))].filter((x) => get(`f:${x}`)?.dept);
  const others = [...new Set(may.map((x) => get(`f:${x}`).dept))].filter((d) => d !== n.dept);
  if (!others.length) return { why: "Its specs name no other department that it may use." };
  const row = (d) => h("li", go(`D:${d}`), h("small", ` ${may.filter((x) => get(`f:${x}`).dept === d).join(", ")}`));
  return part(others.length, () =>
    h("div", p("The specs of its folders let it use:"), h("ul.plain", ...others.map(row))),
  );
}

const MAKE = {
  contract: message,
  function: callable,
  test: callable,
  machine,
  wire,
  folder,
  dept: department,
  field: (n, go) => part(null, () => p("Part of ", go(n.parent), ".")),
  table: (n) => part(null, () => lazy(() => codeView(n.file, { from: n.line, to: n.end }))),
};
export function contract(n, go) {
  if (n.fields?.length)
    return part(n.fields.length, () =>
      dl(n.fields.map((x) => [x.n, h("span", typed(x.t, go), x.d ? h("small", ` = ${x.d}`) : "")])),
    );
  if (n.kind === "class" && n.port) return part(n.inside.length, () => list(go, n.inside));
  return MAKE[n.kind]?.(n, go) ?? { why: "None. Nothing is handed over here." };
}
