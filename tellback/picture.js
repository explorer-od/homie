// ---- the whole system in one picture: every part once, and a line for every use that stands in the code

const LINKS = () => D.links?.links || [];
/** What a part is for, or that nobody wrote it down. */
const purposeOf = (p) => p.job || "Nobody wrote down what this part is for.";
const home2 = (id) => (D.stations[id] ? id : id.replace(/\/[^/]*$/, "") || id);
/** The parts that the picture shows, and who uses whom between them. */
function graph() {
  const shown = Object.values(D.stations), known = new Set(shown.map((p) => p.id)), uses = new Map();
  for (const x of LINKS()) { const a = home2(x.from), b = home2(x.to); if (a !== b && known.has(a) && known.has(b)) uses.set(`${a}>${b}`, { from: a, to: b, at: [...(uses.get(`${a}>${b}`)?.at || []), ...x.at], told: x.told }); }
  return { shown, uses: [...uses.values()], met: new Set([...ranThrough()].map(home2)) };
}
/** The parts that hang together through any use, the largest group first. */
function groups2(ids, uses) {
  const left = new Set(ids), out = [];
  for (const id of ids) {
    if (!left.delete(id)) continue;
    const group = [id];
    for (const one of group) for (const x of uses) for (const o of [x.from === one && x.to, x.to === one && x.from]) if (o && left.delete(o)) group.push(o);
    out.push(group);
  }
  return out.sort((a, b) => b.length - a.length);
}
/** Whether a longer way leads there too. Such a line stays, but steps back. */
function longer(x, uses) {
  const seen = new Set(), walk = uses.filter((y) => y.from === x.from && y.to !== x.to).map((y) => y.to);
  for (const id of walk) { if (id === x.to) return true; if (!seen.has(id)) { seen.add(id); if (id !== x.from) walk.push(...uses.filter((y) => y.from === id).map((y) => y.to)); } }
  return false;
}
/** Each part goes below every part that uses it. Parts that use each other share a row. */
function levels2(ids, uses) {
  const next = new Map(ids.map((id) => [id, uses.filter((x) => x.from === id).map((x) => x.to)])), seen = new Map(), low = new Map(), stack = [], ring = new Map();
  const visit = (id) => {
    seen.set(id, seen.size); low.set(id, seen.get(id)); stack.push(id);
    for (const to of next.get(id)) if (!seen.has(to)) { visit(to); low.set(id, Math.min(low.get(id), low.get(to))); } else if (!ring.has(to)) low.set(id, Math.min(low.get(id), seen.get(to)));
    if (low.get(id) === seen.get(id)) for (let one; one !== id;) { one = stack.pop(); ring.set(one, id); }
  };
  for (const id of ids) if (!seen.has(id)) visit(id);
  const level = new Map(), depth = (r) => {
    if (!level.has(r)) level.set(r, Math.max(0, ...uses.filter((x) => ring.get(x.to) === r && ring.get(x.from) !== r).map((x) => depth(ring.get(x.from)) + 1)));
    return level.get(r);
  };
  const rows = [];
  for (const id of ids) (rows[depth(ring.get(id))] ??= []).push(id);
  const rings = new Set(ids.filter((id) => ids.some((o) => o !== id && ring.get(o) === ring.get(id))));
  // A part stands below the ones that use it most, so that the lines stay short.
  const spot = new Map();
  rows.forEach((row) => { row.sort((a, b) => middle2(a, uses, spot) - middle2(b, uses, spot)); row.forEach((id, i) => spot.set(id, (i + 1) / (row.length + 1))); });
  return { rows: rows.filter(Boolean), rings };
}
function middle2(id, uses, spot) { const up = uses.filter((x) => x.to === id && spot.has(x.from)).map((x) => spot.get(x.from)); return up.length ? up.reduce((a, b) => a + b, 0) / up.length : 0.5; }

// ---- lenses: the same picture, coloured by one question at a time

const ranThrough = () => new Set(D.scenarios.flatMap((s) => s.routes).filter((r) => !r.old && r.result === "passed").flatMap((r) => r.steps.flatMap((x) => [x.station, ...(x.asked || []).map((a) => a.station)])));
const ruled = (p) => p.rules.filter((q) => q.tests).length;
const share = (n, of) => (n === of ? "good" : n ? "warnt" : "bad");
/** What each lens asks, its number, what it says of one part, and what its colours mean. */
const LENS = {
  uses: { name: "Connections", icon: "flow", asks: "Who uses whom. A part stands above the parts it uses. Choose one to see its lines.", number: (g) => [g.uses.length], of: (p, g) => { const out = g.uses.filter((x) => x.from === p.id).length, into = g.uses.filter((x) => x.to === p.id).length; const dark = (D.links?.blind.language || []).some(([f]) => p.files.includes(f)); return ["", out || into ? `uses ${out}, used by ${into}` : dark ? "its imports can't be read yet" : D.areas[p.area]?.name || ""]; } },
  built: { name: "Built", icon: "layers", asks: "What exists in the code, and what is only planned.", number: (g) => [g.shown.filter((p) => p.built).length, g.shown.length], of: (p) => (p.built ? ["good", p.files.length ? many(p.files.length, "code file") : "here, holds no code"] : ["none", "planned"]) },
  rules: { name: "Rules tested", icon: "check", asks: "How many of a part's written rules have a test that is named after them. The name is its author's claim.", number: (g) => { const all = g.shown.filter((p) => p.built).flatMap((p) => p.rules); return [all.filter((q) => q.tests).length, all.length]; }, of: (p) => (!p.built ? ["none", "planned"] : p.rules.length ? [share(ruled(p), p.rules.length), `${ruled(p)} of ${p.rules.length} rules`] : ["none", "no written rules"]) },
  proven: { name: "Proven", icon: "shield", asks: "What still holds when its code is broken on purpose: a test must notice.", number: (g) => { const all = g.shown.filter((p) => !/\.\w+$/.test(p.id)).map((p) => healthOf(p.id)).filter(Boolean); return measured() ? [all.reduce((n, h) => n + h.proven, 0), all.reduce((n, h) => n + h.of, 0)] : ["–"]; }, of: (p) => { const h = measured() && healthOf(p.id); return h && unsure(h) ? ["none", "run again to know"] : h ? [h.attention.length ? "bad" : share(h.proven, h.of), `${h.proven} of ${h.of} proven`] : ["none", p.built ? "not measured" : "planned"]; } },
  ran: { name: "Seen running", icon: "play", asks: "Which parts a passed walkthrough went through with the code as it is now.", number: (g) => [g.shown.filter((p) => g.met.has(p.id)).length, g.shown.filter((p) => p.built).length], of: (p, g) => (g.met.has(p.id) ? ["good", "seen running"] : ["none", p.built ? "not seen" : "planned"]) },
  changed: { name: "Changed", icon: "differs", asks: "Where this change touches the system.", number: () => [D.review ? D.review.parts.length : 0], of: (p) => { const c = D.review?.parts.find((x) => home2(x.id) === p.id); return c ? ["main", many(c.code + c.tests + c.words, "line")] : ["none", "unchanged"]; } },
};
const lensesOf = () => D.layout.lenses.filter((k) => (k !== "changed" || D.review) && (k !== "uses" || LINKS().length));
let lens = "", lit = "";
/** Changed parts that have no box here, named so that none is missed. */
const elsewhere = (g) => { const gone = (D.review?.parts || []).filter((x) => !g.shown.some((p) => p.id === home2(x.id))).map((x) => x.id); return gone.length ? ` Also changed, without a box here: ${gone.join(", ")}.` : ""; };

/** The picture. It is made of real buttons in rows, and the lines are drawn behind them. */
function wholePicture(start) {
  const g = graph(), names = lensesOf();
  if (!g.shown.length) return "";
  lens = names.includes(start || lens) ? start || lens : names[0];
  const joined = new Set(g.uses.flatMap((x) => [x.from, x.to])), alone = g.shown.filter((p) => !joined.has(p.id)), rings = new Set();
  const box = (id) => { const p = D.stations[id], f = face(id); return el("button.node", { "data-id": id, style: `--tone:${f.tone}`, title: purposeOf(p), on: () => part(id) }, icon(f.icon), el("b", {}, id === "." ? D.name : p.name), el("span.state", {})); };
  const planned = alone.filter((p) => !p.built), apart = alone.filter((p) => p.built);
  const stages = groups2([...joined], g.uses).map((ids) => {
    const uses = g.uses.filter((x) => ids.includes(x.from)).map((x) => ({ ...x, implied: longer(x, g.uses) })), told = levels2(ids, uses);
    told.rings.forEach((id) => rings.add(id));
    return { uses, stage: el("div.system", {}, draw("svg", { class: "wiresOf", "aria-hidden": "true" }), told.rows.map((row) => el("div.row2", {}, row.map(box)))) };
  });
  const say = el("p.soft.asks", { "aria-live": "polite" }), key = el("p.small.soft.keys2", {});
  const pick = el("div.lenses", { role: "group", "aria-label": "Colour the picture by" }, names.map((k) => { const [n, of] = LENS[k].number(g); return el("button.lens", { "data-lens": k, on: () => { lens = k; paint(); } }, icon(LENS[k].icon), el("span", {}, LENS[k].name), el("strong", {}, String(n), of ? el("small", {}, ` / ${of}`) : "")); }));
  const whole = el("section.card.whole", { "aria-label": "The whole system" }, pick, say, stages.map((x) => x.stage),
    apart.length ? el("div.apart", {}, el("h3", {}, LINKS().length ? `${many(apart.length, "part")} with no imports that could be read, to or from another` : "The parts"), el("div.row2", {}, apart.map((p) => box(p.id)))) : "",
    planned.length ? el("details.apart", { open: lens === "built" }, el("summary", {}, el("b", {}, `${planned.length} planned, not in the code`)), el("div.row2", {}, planned.map((p) => box(p.id)))) : "", key);
  function paint() {
    for (const b of pick.children) b.setAttribute("aria-pressed", String(b.dataset.lens === lens));
    say.textContent = LENS[lens].asks + (lens === "proven" && outdated() ? ` ${many(H().measured.gone.length, "test")} ran with older code and don't count until they run again.` : lens === "changed" ? ` The boxes and lines are the code in this folder${D.source?.branch ? `, on ${D.source.branch}` : ""}. The colours are the change.${elsewhere(g)}` : ""); whole.dataset.lens = lens;
    const met = {};
    for (const b of whole.querySelectorAll(".node")) { const [tone, words] = LENS[lens].of(D.stations[b.dataset.id], g); b.dataset.tone = tone; b.querySelector(".state").textContent = words; met[tone] = (met[tone] || 0) + 1; }
    const means = { good: "all of it", warnt: "a part of it", bad: "none of it, or something needs attention", main: "touched", none: "nothing to say" };
    fill(key, lens === "uses" ? [rings.size ? `${many(rings.size, "part")} use each other in a circle: ${[...rings].map((id) => D.stations[id].name).join(", ")}. ` : "No part uses another in a circle. ", "A faint line is also shown by a longer way. ", "A line stands for imports in the code. What goes over a network, through a file or by starting a program has no line."] : Object.entries(means).filter(([k]) => met[k]).map(([k, x]) => el("span.keyOf", {}, el(`i.${k}`), `${x} (${met[k]})`)));
  }
  function wires({ stage, uses }) {
    const lines = stage.querySelector(".wiresOf");
    const at2 = stage.getBoundingClientRect(), spot = (id) => stage.querySelector(`[data-id="${CSS.escape(id)}"]`).getBoundingClientRect();
    lines.setAttribute("viewBox", `0 0 ${at2.width} ${at2.height}`);
    fill(lines, uses.map((x) => {
      const a = spot(x.from), b = spot(x.to), down = b.top >= a.bottom, x1 = a.left + a.width / 2 - at2.left, x2 = b.left + b.width / 2 - at2.left, y1 = (down ? a.bottom : a.top) - at2.top, y2 = (down ? b.top : b.bottom) - at2.top, half = (y2 - y1) / 2;
      return draw("path", { d: `M${x1} ${y1}C${x1} ${y1 + half} ${x2} ${y2 - half} ${x2} ${y2}`, "data-from": x.from, "data-to": x.to, class: x.told === false ? "untold" : x.implied ? "implied" : "" });
    }));
    light(lit);
  }
  function light(id) {
    const near = new Set([id]);
    for (const w of whole.querySelectorAll(".wiresOf path")) { const mine = w.dataset.from === id, me = w.dataset.to === id; w.classList.toggle("out", mine); w.classList.toggle("into", me); if (mine) near.add(w.dataset.to); if (me) near.add(w.dataset.from); }
    whole.classList.toggle("focus", !!id && joined.has(id));
    for (const b of whole.querySelectorAll(".node")) { b.classList.toggle("near", near.has(b.dataset.id)); b.classList.toggle("me", b.dataset.id === id); }
  }
  for (const b of whole.querySelectorAll(".system .node")) { b.addEventListener("pointerenter", () => light(b.dataset.id)); b.addEventListener("focus", () => light(b.dataset.id)); b.addEventListener("pointerleave", () => light(lit)); b.addEventListener("blur", () => light(lit)); }
  whole.light = light;
  for (const x of stages) new ResizeObserver(() => wires(x)).observe(x.stage);
  paint();
  return whole;
}
/** Keep the lines of the part whose panel is open. */
function chosen(id) { lit = id; document.querySelector(".whole")?.light(id); }

/** Which parts one part uses and who uses it, each with the line of code that shows it. */
function wiring(id) {
  const mine = LINKS().filter((x) => x.from === id || home2(x.from) === id), me = LINKS().filter((x) => x.to === id || home2(x.to) === id), outside = [...new Set(Object.entries(D.links?.outside || {}).filter(([k]) => home2(k) === id).flatMap(([, v]) => v))];
  const row = (x, other) => el("li", {}, el("button.more", { on: () => part(home2(other)) }, D.stations[other]?.name || other), " ", el("span.soft.small", {}, many(x.at.length, "place")), " ", src("code", ...x.at[0]), x.told === false ? el("span.bad.small", {}, " Its own notes don't name this use") : "");
  const list = (name, rows, none) => [el("h3", {}, name), rows.length ? el("ul.wires", {}, some(rows, 8)) : el("p.soft.small", {}, none)];
  return !D.links ? "" : [list("Uses", mine.filter((x) => home2(x.to) !== id).map((x) => row(x, x.to)), "Imports no other part"), list("Used by", me.filter((x) => home2(x.from) !== id).map((x) => row(x, x.from)), "No other part imports it"), outside.length ? [el("h3", {}, "Needs from outside"), el("p", {}, outside.join(", "))] : ""];
}

// ---- is everything here

const ROLE = { runtime: "Code that runs", helper: "Helpers", contract: "Contracts", interface: "Interfaces", fixture: "Test support", migration: "Migrations", tests: "Tests", docs: "Documents", tools: "Tools", generated: "Generated", config: "Settings", archive: "Archive", other: "Not sorted" };
/** Every file once, added up. Below it, what this page can't know. */
function ledger() {
  const files = D.inventory || [], roles = Object.keys(ROLE).map((k) => [k, files.filter((f) => f[2] === k)]).filter(([, x]) => x.length), sum = roles.reduce((n, [, x]) => n + x.length, 0), blind = D.links?.blind || {}, waiting = D.scenarios.reduce((n, s) => n + s.waiting, 0);
  const paths = (list) => el("ul.paths", {}, some(list.map(([f, line]) => el("li", {}, el("code", {}, f), line > 1 ? `, line ${line}` : "")), 12));
  const gap = (n, says, list, go2) => (n ? el("details.blank", {}, el("summary", {}, el("b", {}, n.toLocaleString("en")), " ", says.replace(/^([^|]+)\|(\1\w+)/, n === 1 ? "$1" : "$2")), list?.length ? paths(list) : "", go2 || "") : "");
  const listing = el("div", {}), choose = (k) => { for (const b of bar.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.role === k)); const mine = roles.find(([r]) => r === k)[1]; fill(listing, el("ul.paths", {}, some(mine.map(([f, id, , why]) => el("li", {}, el("code", {}, f), el("span.soft.small", {}, ` ${D.stations[id]?.name || id}. ${why}`))), 12))); };
  const bar = el("div.roles", {}, roles.map(([k, x]) => el("button.role", { "data-role": k, "aria-pressed": "false", on: () => choose(k) }, el("span.meter", { "aria-hidden": "true" }, el("i", { style: `width:${(100 * x.length) / sum}%` })), el("span", {}, ROLE[k]), el("b", {}, String(x.length)))));
  const silent = Object.values(D.stations).filter((p) => !p.job), unruled = D.catalogue.tests.filter((t) => !t.rule).length, unsorted = roles.find(([k]) => k === "other")?.[1] || [];
  const gaps = [gap(unsorted.length, "file|files of no known kind", unsorted.map((f) => [f[0], 0])), gap(silent.length, "part|parts without a word about what they are for", silent.map((p) => [p.id, 0])), gap(blind.language?.length, "code file|code files in a language whose imports can't be read yet, so without lines in the picture", blind.language), gap(blind.running?.length, "place|places where the code chooses what it loads while it runs, so the line can't be known", blind.running), gap(blind.missing?.length, "line|lines that need a file that isn't here", blind.missing), gap(D.unseen?.length, "code file|code files that no recorded walkthrough went through", D.unseen?.map((f) => [f, 0])), gap(waiting, "test|tests of walkthroughs not run yet", null), gap(unruled, "test|tests named after no rule", null, el("button.more", { on: () => goTests() }, "See the tests"))].filter(Boolean);
  return !files.length ? "" : [el("h2.sect", {}, "Is everything here?"), el("div.card.room", {}, el(`p.${sum === files.length ? "good" : "bad"}`, {}, icon(sum === files.length ? "works" : "breaks"), " ", el("b", {}, sum === files.length ? `All ${files.length.toLocaleString("en")} files of the project are counted once below.` : `${files.length} files, but ${sum} are counted. This page is not complete.`)), bar, listing,
    gaps.length ? [el("h3", { style: "margin-top:20px" }, "What this page can't tell you"), gaps] : "")];
}
