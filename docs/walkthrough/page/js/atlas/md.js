// homie's own papers, shown whole. Rule names, folders and code names become links to the thing itself.
import { h } from "../dom.js";
import { W, get } from "./nodes.js";
export function inline(text, go, base = "") {
  const out = [];
  let rest = text,
    m;
  const word = (s) => {
    let r = s,
      k;
    while ((k = /\b([A-Z]{2,4}-\d+|GAP-\d+)\b/.exec(r))) {
      if (k.index) out.push(r.slice(0, k.index));
      out.push(get(`r:${k[1]}`) ? go(`r:${k[1]}`, k[1]) : k[1]);
      r = r.slice(k.index + k[0].length);
    }
    if (r) out.push(r);
  };
  while ((m = /\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)/.exec(rest))) {
    if (m.index) word(rest.slice(0, m.index));
    if (m[1]) out.push(h("strong", ...inline(m[1], go, base)));
    else if (m[2]) {
      const id = named(m[2]);
      out.push(id ? go(id, h("code", m[2])) : h("code", m[2]));
    } else {
      const id = target(m[4], base);
      out.push(id ? go(id, m[3]) : m[3]);
    }
    rest = rest.slice(m.index + m[0].length);
  }
  word(rest);
  return out;
}
export const named = (s) => {
  const k = s.replace(/\(\)$/, "");
  if (/^HOMIE_/.test(k) && get(`s:${k}`)) return `s:${k}`;
  if (/^homie\.\w+\/1$/.test(k) && get(`k:${k}`)) return `k:${k}`;
  const hit = (W.byName.get(k) ?? []).filter((x) => /^[cdx]:/.test(x) && !get(x).test);
  return hit.length === 1 ? hit[0] : null;
};
function target(url, base) {
  if (/^https?:/.test(url)) return null;
  const p = [...base.split("/").slice(0, -1)];
  for (const s of url.split("#")[0].split("/"))
    if (s === "..") p.pop();
    else if (s !== "." && s) p.push(s);
  const f = p.join("/");
  return [`p:${f}`, `f:${f.replace(/\/SPEC\.md$/, "")}`, `m:${f}`].find((x) => get(x)) ?? null;
}
export function markdown(text, go, base = "") {
  const out = [],
    L = text.split("\n");
  let i = 0;
  const cells = (l) =>
    l
      .replace(/^\||\|$/g, "")
      .split(/(?<!\\)\|/)
      .map((c) => c.trim());
  while (i < L.length) {
    const l = L[i];
    if (!l.trim()) {
      i++;
      continue;
    }
    let m;
    if ((m = /^(#{1,4}) (.*)/.exec(l))) {
      out.push(h(`h${Math.min(5, m[1].length + 2)}`, ...inline(m[2], go, base)));
      i++;
      continue;
    }
    if (l.startsWith("```")) {
      const a = [];
      i++;
      while (i < L.length && !L[i].startsWith("```")) a.push(L[i++]);
      i++;
      out.push(h("pre", { tabindex: "0" }, a.join("\n")));
      continue;
    }
    if (l.startsWith("|")) {
      const R = [];
      while (i < L.length && L[i].startsWith("|")) R.push(cells(L[i++]));
      const body = R.filter((r) => !r.every((c) => /^:?-+:?$/.test(c))),
        head = body.shift();
      out.push(
        h(
          "div.wide",
          h(
            "table",
            h("thead", h("tr", ...head.map((c) => h("th", ...inline(c, go, base))))),
            h("tbody", ...body.map((r) => h("tr", ...r.map((c) => h("td", ...inline(c, go, base)))))),
          ),
        ),
      );
      continue;
    }
    if (/^(\s*[-*]|\s*\d+\.) /.test(l)) {
      const A = [],
        num = /^\s*\d/.test(l);
      while (i < L.length && (/^(\s*[-*]|\s*\d+\.) /.test(L[i]) || /^\s{2,}\S/.test(L[i]))) {
        if (/^(\s*[-*]|\s*\d+\.) /.test(L[i])) A.push(L[i].replace(/^(\s*[-*]|\s*\d+\.) /, ""));
        else A[A.length - 1] += ` ${L[i].trim()}`;
        i++;
      }
      out.push(h(num ? "ol" : "ul", ...A.map((x) => h("li", ...inline(x, go, base)))));
      continue;
    }
    if (/^---+$/.test(l)) {
      i++;
      continue;
    }
    const P = [l.replace(/^> ?/, "")];
    i++;
    while (i < L.length && L[i].trim() && !/^(#|\||```|\s*[-*] |\s*\d+\. )/.test(L[i]))
      P.push(L[i++].replace(/^> ?/, ""));
    out.push(h("p", ...inline(P.join(" "), go, base)));
  }
  return out;
}
