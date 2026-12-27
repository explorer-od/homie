// The code of a part and the specs that describe it.
import { h, p } from "../dom.js";
import { github, source } from "../data.js";
import { codeView } from "../code.js";
import { get, nodeFor } from "../atlas/nodes.js";
import { markdown } from "../atlas/md.js";
import { between, lazy, short } from "./bits.js";
import { foldersOf } from "./holds.js";

const outside = (file) =>
  p("This file isn't in the page. ", h("a", { href: github(file), target: "_blank", rel: "noopener" }, "Read it on GitHub"));

async function lines(ctx, file, from = 1, to = Infinity) {
  const text = await source(file);
  if (text === undefined) return outside(file);
  if (file.endsWith(".py")) return codeView(file, { from, to, ran: ctx.linesOf(file), text });
  const shown = text.split("\n").slice(from - 1, Math.min(to, from + 400));
  return h("div.code", { tabindex: "0" }, ...shown.map((line, i) => h("div", h("i", String(from + i)), h("span", line))));
}
const fold = (title, make, more = "") => h("details", h("summary", title), lazy(make), more);

const sketch = (n) =>
  h(
    "div",
    h("p.warn", "A sketch of ours. It isn't in the repo and was never compiled."),
    h("pre", { tabindex: "0" }, n.f.code),
  );
const files = (n, ctx, go) => {
  const names = new Set(n.inside.map((x) => get(x)?.file).filter(Boolean));
  const link = (file) => (get(`m:${file}`) ? p(go(`m:${file}`, "Open this file")) : "");
  return h("div", p("Its code, file by file."), ...[...names].map((file) => fold(file, () => lines(ctx, file), link(file))));
};
const wire = (n, ctx) =>
  h(
    "div",
    ...n.w.calls
      .map((call) => get(call.node ?? nodeFor(call.file, call.fn)))
      .filter(Boolean)
      .map((x) => fold(short(x), () => lines(ctx, x.file, x.line, x.end))),
  );
const loop = (n, ctx, go) => {
  const x = get(n.code);
  return h("div", lazy(() => lines(ctx, x.file, x.line, x.end)), p(go(x.id, "Open it")));
};
const schema = (n) => lazy(async () => h("pre", { tabindex: "0" }, await source(n.schema ?? n.file)));
const own = (n, ctx, go) =>
  h(
    "div",
    ctx.linesOf(n.file).size ? h("p.soft", "Lines that ran in this request are marked.") : "",
    lazy(() => lines(ctx, n.file, n.line, n.end)),
    p(
      h("a", { href: github(n.file, n.line, n.end), target: "_blank", rel: "noopener" }, "The same lines on GitHub"),
      n.kind !== "module" && get(`m:${n.file}`) ? h("span", " · ", go(`m:${n.file}`, "The whole file")) : "",
    ),
    n.calls?.length
      ? h("p.soft", "Named here: ", ...between([...new Set(n.calls.map(([a]) => a))].slice(0, 12).map((x) => go(x)), ", "))
      : "",
  );

const KINDS = { firmware: sketch, wire, loop, contract: schema, field: schema };
const NO_CODE = {
  dept: "None of its own. The machines inside have it.",
  gap: "None. That is the gap.",
  scenario: "None of its own. The machines it passes have it.",
  flow: "None of its own. Open a machine or a function above.",
};
export function codePart(n, ctx, go) {
  let make = KINDS[n.kind];
  if (n.kind === "machine" && n.inside.some((x) => get(x)?.file)) make = files;
  if (!make && n.file && n.line && n.kind !== "gap") make = own;
  if (make) return { build: () => make(n, ctx, go) };
  return { why: NO_CODE[n.kind] ?? (n.state === "planned" ? "None in the repo yet." : "None. It is made of other parts; open them.") };
}

const TOP = ["README.md", "CONSTITUTION.md", "SPEC.md"];
export function specsOf(n) {
  if (n.kind === "paper") return [n.file];
  if (n.kind === "home") return TOP;
  if (n.kind === "touch") return n.p.papers.filter((f) => f.endsWith(".md"));
  if (n.kind === "part") return ["patch/parts/SPEC.md"];
  if (n.kind === "firmware") return ["patch/SPEC.md", `patch/${n.f.module}/SPEC.md`];
  if (n.kind === "wire") return [...new Set([n.w.from, n.w.to].flatMap((m) => specsOf(get(`x:${m}`))))];
  if (n.kind === "loop") return ["harness/runner/SPEC.md"];
  if (["dept", "machine"].includes(n.kind)) {
    const papers = n.inside.filter((x) => x.startsWith("p:")).map((x) => get(x).file);
    return [...new Set([...foldersOf(n).map((f) => f.spec), ...papers])].filter(Boolean);
  }
  return n.spec ? [n.spec] : [];
}
export function specPart(n, go) {
  const names = specsOf(n);
  const paper = async (file) => {
    const text = await source(file);
    if (text === undefined) return outside(file);
    return h("div.paper", file.endsWith(".md") ? markdown(text, go, file) : h("pre", { tabindex: "0" }, text));
  };
  const one = (file) => h("details", { open: names.length === 1 || null }, h("summary", file), lazy(() => paper(file)));
  if (names.length) return { count: names.length > 1 ? names.length : null, build: () => h("div", ...names.map(one)) };
  return {
    why: ["scenario", "flow"].includes(n.kind)
      ? "None. It's an example of ours. The specs are with the parts it uses."
      : "None. No paper of homie's describes it.",
  };
}
