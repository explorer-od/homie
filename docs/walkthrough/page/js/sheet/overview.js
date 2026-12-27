// The first section: what a thing is, and where it belongs.
import { h, p } from "../dom.js";
import { SCENES } from "../data.js";
import { KINDS, W, get, path, machineOf, deptOf } from "../atlas/nodes.js";
import { inline } from "../atlas/md.js";
import { between, code, dl, list, short, tag } from "./bits.js";

const HOW = {
  test: "a test of this walkthrough shows it",
  "test of homie": "a test of homie's own shows it",
  run: "seen in a recorded run",
  code: "read in the code",
  document: "homie's own documents say it",
};
const fileLink = (n, go) => go(n.file.endsWith(".py") ? `m:${n.file}` : get(`p:${n.file}`) ? `p:${n.file}` : n.id, n.file);

function inCode(n, go) {
  if (n.kind === "contract") return n.cls ? go(n.cls) : null;
  if (n.kind === "function") return code(`${short(n)}(${(n.args ?? []).map((a) => a.n).join(", ")})`);
  if (n.kind === "class") return h("span", code(n.name), n.bases?.length ? ` (${n.bases.join(", ")})` : "");
  if (!n.cls) return null;
  const named = (name) => {
    const hit = (W.byName.get(name) ?? []).find((id) => id.startsWith("c:"));
    return hit ? go(hit, code(name)) : code(name);
  };
  return h("span", ...between(n.cls.split(", ").map(named), ", "));
}

function whereIs(n, go) {
  if (!n.file) return n.path ? code(n.path) : null;
  const lines = n.line && n.kind !== "module" ? `, line ${n.line}${n.end > n.line ? ` to ${n.end}` : ""}` : "";
  return h("span", fileLink(n, go), lines);
}

function plug(n, go) {
  if (n.fits) return h("span", "An adapter. It plugs into ", go(n.fits), ".");
  if (!n.port) return null;
  const one = (id) => h("span", go(id), /Fake|NoEngine/.test(get(id).name) ? " (stand-in)" : "");
  return h("span", "A socket. What fits: ", ...between(n.port.map(one), ", "));
}

const smallest = (file, line) =>
  Object.values(W.N)
    .filter((x) => x.file === file && ["function", "class", "module", "paper"].includes(x.kind))
    .filter((x) => x.line <= line && x.end >= line)
    .sort((a, b) => a.end - a.line - (b.end - b.line))[0]?.id;

function gapRows(n, go) {
  const g = W.gaps.gaps.find((x) => `g:${x.id}` === n.id);
  const places = g.at.map((a) => go(smallest(a.file, a.line), `${a.file.split("/").pop()}:${a.line}`));
  const plan = g.spec ?? (g.how === "document" ? g.at[0].file : null);
  return [
    ["Today", g.today],
    ["You notice", g.hears],
    ["It needs", g.needs],
    ["Planned in", plan ? go(`p:${plan}`, plan) : "No document of homie's plans this."],
    ["How we know", HOW[g.how]],
    ["Where", h("span", ...between(places, ", "))],
    g.at.some((a) => a.stale) ? ["Out of date?", "Homie's code has changed here since this was written."] : ["", null],
  ];
}

const ROWS = {
  gap: gapRows,
  touch: (n, go) =>
    [
      ["Hardware", "hard"],
      ["Software", "soft"],
      ["Sends", "sends"],
      ["Gets", "gets"],
      ["When the line breaks", "off"],
    ].map(([label, key]) => [label, n.p.says[key] ? h("span", ...inline(n.p.says[key][0], go)) : null]),
  firmware: (n, go) => [["Follows", h("span", ...between(n.f.by.filter((x) => get(`r:${x}`)).map((x) => go(`r:${x}`)), ", "))]],
  scenario: (n) => [["What stands behind it", SCENES.find((s) => s.id === n.s.id).proof]],
  rule: (n) => [
    ["It must hold", n.says],
    ["The tests try", n.breaks],
  ],
  field: (n) => [
    ["Type", n.type],
    ["Needed", n.required ? "yes" : "no"],
    ["Written by", n.by?.[0]],
    ["Read by", n.by?.[1]],
  ],
  ability: (n) => Object.entries(n.facts ?? {}).map(([a, b]) => [a, String(b)]),
  state: (n) => [["Starts as", code(n.what)]],
  block: (n) => [["In code", code(n.b.t)]],
  folder: (n) => [["Level", n.level]],
  function: (n) => [["Hands back", n.gives ? code(n.gives) : null]],
};

const calls = (n, go) =>
  h(
    "ol.plain",
    ...n.f.edges.map(([a, b, fn, node, , more]) => {
      const to = get(`e:${a}>${b}`) ? `e:${a}>${b}` : `x:${b}`;
      const who = a === b ? [": "] : [" to ", go(to, get(`x:${b}`).name), " "];
      return h("li", go(`x:${a}`), ...who, node ? go(node, code(fn)) : code(fn), more ? `, ${more}` : "");
    }),
  );
const MORE = {
  dept: () => h("p.soft", "A department is our way of grouping homie's folders. Its machines are inside."),
  scenario: (n) => (n.s.note ? h("p.soft", n.s.note) : ""),
  flow: calls,
  list: (n, go) => list(go, n.inside),
  home: (n, go) => h("details", h("summary", "Files at the top of the repo"), list(go, n.files)),
};

export function overview(n, go) {
  const dept = deptOf(n.id);
  const machine = machineOf(n.id);
  const above = path(n.id).slice(0, -1);
  const rows = [
    ["What it is", KINDS[n.kind][1]],
    ["In the code", inCode(n, go)],
    ["Department", dept && n.kind !== "dept" ? go(dept.id) : null],
    ["Machine", machine && machine !== n.id ? go(machine) : null],
    ["Where", whereIs(n, go)],
    ["State", n.state && n.kind !== "gap" ? tag(n.state) : null],
    ["Port", plug(n, go)],
    ...(ROWS[n.kind]?.(n, go) ?? []),
  ];
  return h(
    "div",
    n.says && !["gap", "rule"].includes(n.kind) ? h("p.big", ...inline(n.says, go)) : "",
    n.why ? p(n.why) : "",
    dl(rows),
    MORE[n.kind]?.(n, go) ?? "",
    above.length > 1 ? h("p.soft", "It sits in: ", ...between(above.map((id) => go(id)), " › ")) : "",
  );
}
