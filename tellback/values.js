// ---- where words and values come from

const FROM = { run: ["from the run", "Seen while the test ran"], code: ["from the code", "Read from the code by a program"], person: ["project text", "Words that stand in the project, next to the code. Tellback can't tell who approved them"], log: ["from the log", "Written by the program itself while it ran"] };
/** A mark that tells where something comes from. Press it to see the exact place. */
const src = (kind, file, line, code) => el(`button.src.${kind}`, { title: FROM[kind][1], on: () => panel(el("p.soft", {}, "Where this comes from"), el("h2", {}, cap(FROM[kind][0])), el("p", {}, `${FROM[kind][1]}.`), el("p.big", { style: "margin-top:14px" }, file ? `${file}${line ? `, line ${line}` : ""}` : `${route().test}, recorded ${route().when || "just now"}`), code ? listing(D.code[code].text, D.code[code].start, new Set([line])) : "") }, FROM[kind][0]);
const listing = (text, start, marked, kinds = {}) => el("pre", {}, text.split("\n").map((t, i) => el(`div${marked.has(start + i) ? ".ran" : ""}${kinds[start + i] ? `.${kinds[start + i]}` : ""}`, {}, el("span.ln", {}, String(start + i)), t || " ")));
const row = (...cells) => el("tr", {}, cells.map((c) => (c instanceof Element && c.tagName === "TD" ? c : el("td", {}, c))));
const heads = (...names) => el("tr", {}, names.map((n) => el("th", {}, n)));
const plain = (v) => (v === true ? "yes" : v === false ? "no" : v === null || v === undefined || v === "" ? "empty" : typeof v === "object" ? (Array.isArray(v) ? (v.length ? v.map(plain).join(", ") : "none") : words(v.$type || "a value")) : String(v));

// ---- data: a value, the format it has, and what a part made of it

const nothing = (v) => v === null || v === undefined || v === "" || (typeof v === "object" && !Object.keys(v).filter((k) => k !== "$type").length);
/** Any value, as names and values. */
function value(v, most = 5) {
  if (v === null || v === undefined) return el("span.soft", {}, "nothing");
  if (typeof v !== "object") return plain(v);
  if (Array.isArray(v)) return !v.length ? el("span.soft", {}, "none") : v.every((x) => typeof x !== "object" || x === null) ? v.map(plain).join(", ") : el("div", {}, v.map((x) => value(x, 4)));
  const rows = Object.entries(v).filter(([k]) => k !== "$type"), full = rows.filter(([, x]) => !nothing(x)), bare = rows.filter(([, x]) => nothing(x));
  if (!rows.length) return el("span.soft", {}, v.$type ? words(v.$type) : "nothing");
  const means = Object.fromEntries(Object.entries(D.contracts[v.format]?.properties || {}).map(([k, f]) => [k, f.description]));
  const list = el("dl"), one = ([k, x]) => [el("dt", { title: means[k] }, words(k)), el("dd", {}, value(x, 3))];
  list.append(...full.slice(0, most).flatMap(one));
  const rest = [...full.slice(most), ...bare];
  return el("div", {}, list, rest.length ? el("button.more.small", { on: (e) => { list.append(...rest.flatMap(one)); e.target.remove(); } }, `${rest.length} more`) : "");
}
/** Which format a value has. A value without one never looks like a message. */
function badge(p) {
  if (!p.type && !p.contract) return el("p.badge.inside", {}, "Plain values, no contract");
  if (!p.contract) return el("button.badge.inside", { title: "Used only between parts. No format is written down for it.", on: () => kindOf(p.type) }, `Inside only, no contract: ${words(p.type)}`);
  const bad = p.held.filter((h) => h.bad);
  return el(`button.badge.message${bad.length ? ".broken" : ""}`, { on: () => message(D.contracts[p.contract], p.held) }, icon(bad.length ? "breaks" : "letter"), el("b", {}, p.contract), bad.length ? `${bad.length} fields don't fit` : `all ${p.held.length} fields fit`);
}
/** A message next to its contract: what each field is for, what it may be, what it is, and whether it fits. */
const fields = (held) => el("table", {}, heads("Field", "What it is for", "May be", "Is", ""), held.map((h) => row(el("td", { style: "white-space:nowrap" }, words(h.name)), h.says, el("td.soft", {}, h.type, h.limit ? `, ${h.limit}` : ""), el("td", {}, el("b", {}, h.given ? cut(plain(h.value), 90) : "left out")), h.bad ? el("span.bad", {}, cap(h.bad)) : el("span.good", { title: "It fits" }, icon("past")))));
function message(c, held) {
  const good = c.examples.filter((x) => !/invalid|bad/.test(x.file)), bad = c.examples.filter((x) => !good.includes(x)), show = (x) => el("details", {}, el("summary", {}, x.file.split("/").at(-1)), el("pre", {}, el("div", {}, x.text)));
  panel(el("p.soft", {}, "Contract"), el("h2", {}, c.format), el("p", {}, c.says), src("person", c.file), el("h3", {}, held ? "What it held here" : "Its fields"),
    held ? fields(held) : el("table", {}, heads("Field", "What it is for"), Object.entries(c.properties).map(([k, f]) => row(words(k), f.description || ""))),
    good.length ? [el("h3", {}, "Examples that must be accepted"), good.map(show)] : "", bad.length ? [el("h3", {}, "Examples that must be refused"), bad.map(show)] : "");
}
function kindOf(name) {
  const t = D.types[name];
  panel(el("p.soft", {}, "Inside only, no contract"), el("h2", {}, words(name)), el("p", {}, t?.says || ""), t ? [src("code", t.file, t.line), el("h3", {}, "What it can hold"), el("table", {}, heads("Name", "Kind"), Object.entries(t.fields).map(([k, f]) => row(words(k), el("code", {}, f))))] : "");
}
/** What a part added, changed, kept and left out, compared with what it got. */
function changed(x) {
  const c = x.change, no = el("p.soft", {}, x.raised ? "It failed, so nothing was passed on." : "It passed nothing on, so there is nothing to compare.");
  if (x.raised || !c.added || nothing(x.gave)) return no;
  const list = (what, name, items, one) => (items.length ? el(`div.${what}`, {}, el("h3", {}, `${name} (${items.length})`), some(items.map(one), 6)) : "");
  return el("div.four", {}, list("added", "New", c.added, ([n, v, from]) => el("p", {}, el("span.soft", {}, `${words(n)} `), el("b", {}, cut(plain(v), 60)), from ? el("span.soft", {}, ` (${words(from)})`) : "")),
    list("changed", "Changed", c.changed, ([n, was, now]) => el("p", {}, el("span.soft", {}, `${words(n)} `), el("s", {}, cut(plain(was), 40)), " → ", el("b", {}, cut(plain(now), 40)))),
    list("kept", "Passed on as it was", c.kept, ([n, v]) => el("p", {}, el("span.soft", {}, `${words(n)} `), cut(plain(v), 60))), list("left", "Not passed on", c.left, ([n, v]) => el("p", {}, el("span.soft", {}, `${words(n)} `), cut(plain(v), 60))));
}
/** A list that shows its first lines, and the rest on demand. */
function some(items, most) {
  const box = el("div", {}, items.slice(0, most));
  if (items.length > most) box.append(el("button.more.small", { on: (e) => e.target.replaceWith(...items.slice(most)) }, `${items.length - most} more`));
  return box;
}

