// ---- walkthroughs: the same request on the old and the new code, side by side

let walkAt = "", walkShow = "affected", stepAt = -1, running = 0;
const SHOWS = {
  affected: ["Affected", AFFECTED],
  changed: ["End differently", CHANGED],
  inside: ["Another way", ["inside"]],
  runs: ["Same steps", ["runs"]],
  all: ["All", Object.keys(WALK)],
};
const listed = () => walksOf().filter((w) => SHOWS[walkShow][1].includes(w.status));
const current = () => walksOf().find((w) => w.test === walkAt) || listed()[0];

function openWalk(test) {
  stopDiff();
  walkAt = test; stepAt = -1;
  const w = current();
  if (w && !SHOWS[walkShow][1].includes(w.status)) walkShow = "all";
  openTab("walks");
  $(".walkDetail")?.scrollIntoView({ block: "nearest" });
}
/** The next or the one before, of the walkthroughs or of the differences in one. */
function nextWalk(by) {
  const all = listed(), i = all.findIndex((w) => w.test === current()?.test);
  if (all.length) openWalk(all[(i + by + all.length) % all.length].test);
}
function nextDiff(by) {
  const rows = current()?.rows || [], marks = rows.map((r, i) => (r.is !== "same" || ranChanged(stepOf(current(), r)) ? i : -1)).filter((i) => i >= 0);
  if (!marks.length) return false;
  const next = by > 0 ? marks.find((i) => i > stepAt) ?? marks[0] : [...marks].reverse().find((i) => i < stepAt) ?? marks.at(-1);
  showStep(next);
  return next !== marks.at(-1);
}
function stopDiff() { clearTimeout(running); running = 0; const b = $(".playDiff"); if (b) b.textContent = "▶ Play the differences"; }
function playDiff() {
  if (running) return stopDiff();
  stepAt = -1;
  const step = () => {
    const more = nextDiff(1), b = $(".playDiff");
    if (b) b.textContent = "❚❚ Pause";
    running = more ? setTimeout(step, 2200) : 0;
    if (!more && b) b.textContent = "▶ Play the differences";
  };
  running = setTimeout(step, 50);
}

/** Whether a step ran a changed line. An empty list of lines is no change. */
const ranChanged = (step) => Object.keys(step.changed || {}).length > 0;
const stepOf = (w, row) => (row.now === null ? w.before[row.was] : w.after[row.now]);

function walkList() {
  const groups = new Map();
  for (const w of listed()) (groups.get(w.scenario) || groups.set(w.scenario, []).get(w.scenario)).push(w);
  return el("nav.walkList", { "aria-label": "Walkthroughs" },
    el("div.chips", {}, Object.entries(SHOWS).map(([k, [says, which]]) => el("button", { "aria-pressed": String(k === walkShow), on: () => { walkShow = k; walkAt = ""; openTab("walks"); } }, says, el("span.n", {}, String(walksOf().filter((w) => which.includes(w.status)).length))))),
    [...groups].map(([name, all]) => [el("h3", {}, cap(name)), all.map((w) => el("button.walkRow", { "aria-current": w.test === current()?.test ? "true" : undefined, on: () => openWalk(w.test) }, el(`i.sq.${w.status}`), el("span", {}, w.title, el("span.soft.small", {}, w.why.length ? w.why.join(", ") : WALK[w.status][1])), looked().has(`walk:${w.test}`) ? el("span.good", { title: "Looked at" }, icon("past")) : ""))]),
    listed().length ? "" : el("p.soft.small", {}, "None of this kind."));
}

/** What came out, on each side. */
function outcomes(w) {
  const cell = (label, was, now) => { const [a, b] = words2(was || "", now || ""); return el(`tr${was === now ? "" : ".moved"}`, {}, el("th", {}, label), el("td", {}, was ? a : el("span.soft", {}, "nothing")), el("td", {}, now ? b : el("span.soft", {}, "nothing"))); };
  return el("table.outcomes", {}, el("tr", {}, el("th"), el("th", {}, "Before"), el("th", {}, "Now")),
    cell("Said", w.was.ends, w.now.ends), cell("Really there", w.was.there, w.now.there), cell("Test", w.was.result, w.now.result),
    w.was.why || w.now.why ? cell("Why", w.was.why, w.now.why) : "",
    (w.shaky || []).length ? el("tr", {}, el("th", {}, ""), el("td.soft.small", { colspan: 2 }, "The old code already ends in either of these, depending on which comes first. The change did not cause it.")) : "",
    w.added.length || w.gone.length ? el("tr.moved", {}, el("th", {}, "Log"), el("td", {}, w.gone.map((x) => el("div", {}, el("del", {}, x)))), el("td", {}, w.added.map((x) => el("div", {}, el("ins", {}, x))))) : "");
}

function stepCell(step, tone) {
  if (!step) return el("div.cell.none");
  const st = D.stations[step.station];
  return el(`div.cell.${tone}`, {}, el("div.line", {}, el("span.no", {}, step.no), el("b", {}, st?.name || step.station), ranChanged(step) ? el("i.ran", { title: "Ran changed lines" }) : ""),
    el("div.small", {}, step.says || cap(words(step.fn.split(".").at(-1)))), step.raised ? el("div.small.bad", {}, cut(step.raised, 90)) : step.returned ? el("div.small.soft", {}, "→ ", cut(step.returned, 70)) : "");
}
const HELD = { got: "Got", gave: "Gave", returned: "Said back", carried: "Carried", raised: "Error", checks: "Checks", saved: "Saved", calls: "Asked and called" };
const shownValue = (key, x) => (key === "checks" ? (x || []).map(([says, yes]) => `${yes ? "yes" : "no"}  ${says}`).join("\n") : key === "calls" ? (x || []).map(([fn, back]) => `${fn}${back ? ` → ${back}` : ""}`).join("\n") : typeof x === "string" ? x : x === null || x === undefined ? "" : JSON.stringify(x, null, 1));
/** Two values, line by line: what only one side has is marked. */
function sideBySide(a, b) {
  const left = a.split("\n"), right = b.split("\n"), mark = (lines, other, tag) => lines.map((l) => el("div", {}, other.includes(l) ? l || " " : el(tag, {}, l || " ")));
  return el("div.two.values", {}, el("pre", {}, mark(left, right, "del")), el("pre", {}, mark(right, left, "ins")));
}
/** Everything about one step, on demand. */
function stepDetail(w, row) {
  const was = row.was === null ? null : w.before[row.was], now = row.now === null ? null : w.after[row.now], step = now || was;
  const keys = row.is === "changed" ? row.what : ["got", "returned", "checks"];
  const lines = Object.keys(step.changed || {}).map((file) => {
    const near = hunksOf(review().patches[file]).flatMap((h) => h.lines).filter((l) => (now ? l.b !== "" && l.b >= step.first && l.b <= step.last : l.a !== "" && l.a >= step.first && l.a <= step.last));
    return near.some((l) => l.kind !== "ctx") ? el("div", {}, el("p.small.soft", {}, "Changed lines this step ran · ", el("button.more", { on: () => follow({ view: "code", id: file }) }, file)), el("div.hunk", {}, diffRows(near, spans(review().unrun[file])))) : "";
  });
  return el("div.stepDetail", {}, keys.map((k) => { const a = was ? shownValue(k, was[k]) : "", b = now ? shownValue(k, now[k]) : ""; return a || b ? el("div", {}, el("p.small", {}, el("b", {}, HELD[k]), a === b ? el("span.soft", {}, " the same") : ""), a === b ? el("pre", {}, el("div", {}, a)) : sideBySide(a, b)) : ""; }), lines,
    el("p.small", {}, el("button.more", { on: () => part(step.station) }, `About ${D.stations[step.station]?.name || step.station}`)));
}
function showStep(i) {
  stepAt = i;
  const rows = [...document.querySelectorAll(".stepRow")];
  for (const d of document.querySelectorAll(".stepDetail")) d.remove();
  for (const r of rows) r.setAttribute("aria-expanded", "false");
  const w = current(), at2 = document.querySelector(`.stepRow[data-row="${i}"]`);
  if (!at2) { const fold = document.querySelector(`.folded[data-from="${i}"]`) || [...document.querySelectorAll(".folded")].find((f) => +f.dataset.from <= i && +f.dataset.to >= i); if (fold) { fold.click(); showStep(i); } return; }
  at2.setAttribute("aria-expanded", "true");
  at2.after(stepDetail(w, w.rows[i]));
  at2.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" });
  const all = [...document.querySelectorAll(".belt.free .machine")], here = all.findLast((m) => +m.dataset.n <= i), belt = $(".belt.free");
  for (const m of all) m.classList.toggle("now", m === here);
  if (here) belt.scrollTo({ left: here.offsetLeft - (belt.clientWidth - here.offsetWidth) / 2, behavior: calm ? "auto" : "smooth" });
}
function stepRow(w, row, i) {
  const was = row.was === null ? null : w.before[row.was], now = row.now === null ? null : w.after[row.now];
  const tone = { same: ["", ""], changed: ["changed", "changed"], added: ["", "added"], removed: ["removed", ""] }[row.is];
  return el(`button.stepRow.${row.is}`, { "data-row": i, "aria-expanded": "false", "aria-label": `Step ${i + 1}: ${row.is}`, on: (e) => (e.currentTarget.getAttribute("aria-expanded") === "true" ? (e.currentTarget.nextSibling.remove(), e.currentTarget.setAttribute("aria-expanded", "false")) : showStep(i)) }, stepCell(was, tone[0]), stepCell(now, tone[1]));
}
/** Long runs of equal steps fold away, so the differences stand out. */
function stepRows(w) {
  const quiet = (r) => r.is === "same" && !ranChanged(stepOf(w, r));
  const out = [];
  for (let i = 0; i < w.rows.length;) {
    let j = i; while (j < w.rows.length && quiet(w.rows[j])) j++;
    if (j - i >= 4) {
      const from = i, to = j;
      out.push(stepRow(w, w.rows[from], from), el("button.folded", { "data-from": from + 1, "data-to": to - 2, on: (e) => e.currentTarget.replaceWith(...w.rows.slice(from + 1, to - 1).map((r, k) => stepRow(w, r, from + 1 + k))) }, `${to - from - 2} steps the same`), stepRow(w, w.rows[to - 1], to - 1));
      i = to;
    } else { out.push(stepRow(w, w.rows[i], i)); i++; }
  }
  return out;
}
/** The same line as in a walkthrough, with what is new, gone or different. Long runs of equal steps are one stop. */
function changedLine(w) {
  const quiet = (r) => r.is === "same" && !ranChanged(stepOf(w, r)), out = [];
  for (let i = 0; i < w.rows.length;) {
    let j = i; while (j < w.rows.length && quiet(w.rows[j])) j++;
    if (j > i) { const from = i, one = j - i === 1 && stepOf(w, w.rows[i]); out.push({ n: from, state: "same", icon: one ? face(one.station).icon : "past", tone: one ? face(one.station).tone : "var(--edge)", no: one ? one.no : "", name: one ? D.stations[one.station]?.name || one.station : `${j - i} steps`, says: "As before", on: () => showStep(from) }); i = j; continue; }
    const r = w.rows[i], step = stepOf(w, r), at2 = i, kind = r.is === "same" ? "ran" : r.is, f = face(step.station);
    out.push({ n: i, id: step.station, state: kind, icon: f.icon, tone: f.tone, no: step.no, name: D.stations[step.station]?.name || step.station, says: step.says || cap(words(step.fn.split(".").at(-1))), on: () => showStep(at2), more: [el(`span.tag2.${DIFF[kind][0]}`, {}, icon("differs"), DIFF[kind][1])] });
    i++;
  }
  return el("div.belt.free", { tabindex: 0, role: "group", "aria-label": "What is different on the way" }, el("div.rail", {}, out.map(machine), el("div.band", { "aria-hidden": "true" })));
}
function walkDetail(w) {
  if (!w) return el("div.walkDetail.card.pad", {}, el("p.soft", {}, "No walkthrough of this kind."));
  const i = D.scenarios.findIndex((s) => s.routes.some((r) => r.test === w.test));
  const [tone, says, means] = WALK[w.status];
  return el("div.walkDetail", {},
    el("section.card.pad", {}, el("div.line", {}, el("h2", {}, w.title), pill(tone, says, means), el("span.grow"), el("label.small", {}, checkbox(`walk:${w.test}`, "Looked at this walkthrough"), " Looked at")),
      el("p.soft.small", {}, `${cap(w.scenario)} · ${w.why.join(", ") || means}`),
      w.status === "same" || (w.was.result === "not run" && w.now.result === "not run") ? el("p", {}, means) : outcomes(w),
      ranLine(w.test), runButton([w.test], "Run this test", true),
      i >= 0 ? el("button.more", { on: () => go({ view: "play", scenario: i, route: D.scenarios[i].routes.findIndex((r) => r.test === w.test), step: 0 }) }, "Walk it on the map, as it is now") : ""),
    w.rows.length ? el("section.card.pad", {}, el("div.line", {}, el("h2", {}, "Step by step"), el("span.grow"), el("button.ghost", { title: "Previous difference (p)", on: () => (stopDiff(), nextDiff(-1)) }, "‹"), el("button.ghost", { title: "Next difference (n)", on: () => (stopDiff(), nextDiff(1)) }, "›"), el("button.main.playDiff", { on: playDiff }, "▶ Play the differences")), changedLine(w),
      el("div.stepHead", {}, el("span", {}, `Before · ${w.before.length} steps`), el("span", {}, `Now · ${w.after.length} steps`)), el("div.steps", {}, stepRows(w))) : "");
}
function walksPage() {
  if (!walksOf().length) return el("p.card.pad.soft", {}, "No test plays a walkthrough here yet.");
  if (!listed().length && walkShow === "affected") walkShow = "all";
  return el("div.split", {}, walkList(), walkDetail(current()));
}
