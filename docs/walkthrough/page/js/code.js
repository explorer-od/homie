// The code view: homie's own source with line numbers, and the lines that ran in the current run lit.
import { h, btn } from "./dom.js";
import { github, source as textOf } from "./data.js";

const WORDS = new Set(
  "False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda nonlocal not or pass raise return try while with yield".split(
    " ",
  ),
);
function colour(line, doc) {
  if (doc) return [h("span.s", line)];
  const out = [];
  let rest = line;
  while (rest) {
    let m;
    if ((m = /^#.*/.exec(rest))) out.push(h("span.c", m[0]));
    else if ((m = /^[rbf]{0,2}("""[^]*?(?:"""|$)|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')/.exec(rest)))
      out.push(h("span.s", m[0]));
    else if ((m = /^[A-Za-z_]\w*/.exec(rest)))
      out.push(
        WORDS.has(m[0]) ? h("span.k", m[0]) : rest.slice(m[0].length).startsWith("(") ? h("span.d", m[0]) : m[0],
      );
    else ((m = /^[^A-Za-z_"'#]+/.exec(rest) ?? [rest[0]]), out.push(m[0]));
    rest = rest.slice(m[0].length);
  }
  return out;
}

export async function codeView(
  file,
  { from = 1, to = Infinity, ran = new Set(), mark = null, whole = false, text = null } = {},
) {
  text ??= await textOf(file);
  if (text === undefined || text === null)
    return h(
      "p.soft",
      `${file} isn't in this page. `,
      h("a", { href: github(file), target: "_blank", rel: "noopener" }, "Read it on GitHub"),
    );
  const all = text.replace(/\n$/, "").split("\n"),
    a = whole ? 1 : Math.max(1, from),
    b = whole ? all.length : Math.min(all.length, to),
    box = h("div.code", { tabindex: "0", role: "region", "aria-label": `Code of ${file}, lines ${a} to ${b}` });
  let doc = false,
    first = null;
  all.forEach((line, i) => {
    const n = i + 1,
      quotes = (line.match(/"""/g) ?? []).length,
      inside = doc || quotes === 1;
    if (quotes === 1) doc = !doc;
    if (n < a || n > b) return;
    const row = h(
      `div${ran.has(n) ? ".ran" : ""}${mark && n >= mark[0] && n <= mark[1] ? ".mark" : ""}`,
      h("i", String(n)),
      h(
        "span",
        ...(file.endsWith(".py")
          ? colour(line, inside && (quotes !== 1 || line.trim().startsWith('"""') || !doc || quotes === 1))
          : [line]),
      ),
    );
    if (!first && (mark ? n === mark[0] : ran.has(n))) first = row;
    box.append(row);
  });
  queueMicrotask(() =>
    requestAnimationFrame(() => {
      if (first && whole) box.scrollTop = first.offsetTop - box.offsetTop - 60;
    }),
  );
  return box;
}
