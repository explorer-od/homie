// ---- health: which questions a part answers, and what proves it

const H = () => D.health, STATE = {
  proven: ["past", "good", "Proven", "Every place in the code was reached by a test, and breaking it made a test fail."],
  tested: ["works", "main", "Tested", "Tests go through it. Nothing was broken on purpose yet, so nobody knows whether they would notice."],
  weak: ["breaks", "warnt", "Not noticed", "Tests go through it, but at least one place could be broken and every test still passed."],
  fake: ["breaks", "warnt", "Only with a stand-in", "A test noticed when it was broken, but that test puts something else in the place of a real part."],
  untested: ["close", "bad", "No test", "The code deals with it, and no test goes to at least one of the places."],
  promised: ["letter", "bad", "Only promised", "The document promises it. No place in the code was recognised, and no test is named after it."],
  open: ["open", "bad", "Nothing found", "Neither the code nor the document says anything that a program recognises."],
  unknown: ["open", "soft", "Not known", "No program can read this language yet."],
  skipped: ["refused", "soft", "Doesn't apply", "A person wrote down why."],
};
const CLOSE = { noticed: "Noticed when this part was broken", asked: "Asks this part itself", ran: "Goes through this part", named: "Only named after its rule, it never came here" };
const measured = () => H()?.tests.length, healthOf = (id) => H()?.parts[id];
/** Tests that ran with older code say nothing now. So nobody knows, and that is no "none". */
const outdated = () => !!H()?.measured?.gone?.length, PAST = ["again", "soft", "Out of date", "Tests ran with older code, and may have reached it. Run them again to know."];
const stateOf = (s) => (s === "untested" && outdated() ? PAST : STATE[s]);
const unsure = (h) => !h.tests.length && outdated();
const stateMark = (s) => { const [draws, tone, name, means] = stateOf(s); return el(`span.${tone}`, { title: `${name}. ${means}` }, icon(draws)); };
const colour = (h) => (unsure(h) ? "soft" : h.attention.length ? "bad" : h.proven === h.of ? "good" : "warnt");
const count = (h) => (unsure(h) ? "Measured with older code" : `${h.proven} of ${h.of} proven`);
const reached = (h) => (unsure(h) ? "run its tests again to know how it copes" : `${many(h.tests.length, "test")}, and how it copes`);
const goHealth = (part) => (stop(), shut(), go({ view: part ? "part" : "health", part: part || "" }));

/** The whole project in a few lines: what is proven, what is open and what isn't built. */
function stands() {
  const all = D.scenarios.flatMap((s) => s.routes), good = all.filter((r) => !r.old && r.result === "passed" && !r.differs), unbuilt = Object.entries(D.stations).filter(([id, x]) => x.job && !x.built && !Object.keys(D.stations).some((y) => y.startsWith(`${id}/`))).map(([, x]) => x);
  const parts = Object.entries(H()?.parts || {}).filter(([id]) => !/\.\w+$/.test(id)).map(([, h]) => h), sum = (f) => parts.reduce((n, h) => n + f(h), 0), of = (s) => sum((h) => h.asks.filter((a) => a.state === s).length);
  const row = (kind, sign, says, open) => el("div.standRow", {}, el(`span.${kind}`, {}, icon(sign)), el("span.grow", {}, says), open || "");
  return [el("h2.sect", {}, "Where it stands"), el("div.card.stands", {},
    !all.length ? "" : row("good", "works", `${good.length} of ${all.length} routes passed, and what was said is what was there, where the test looked`),
    good.length < all.length ? row("bad", "breaks", `${all.length - good.length} ${all.length - good.length > 1 ? "routes don't" : "route doesn't"}: see above`) : "",
    parts.length && measured() ? [row(sum((h) => h.proven) ? "good" : "soft", sum((h) => h.proven) ? "past" : "open", `${sum((h) => h.proven)} of ${sum((h) => h.of)} questions about the parts are proven, by breaking the code on purpose`, el("button.more", { on: () => goHealth() }, "See each part")),
      row("bad", "open", `${sum((h) => h.of - h.proven)} are open: ${Object.entries(STATE).filter(([s]) => !["proven", "skipped"].includes(s) && of(s)).map(([s, x]) => `${of(s)} ${(stateOf(s) || x)[2].toLowerCase()}`).join(", ")}`)] : row("soft", "open", "The parts were not measured yet", el("button.more", { on: () => goHealth() }, "Measure")),
    D.warnings.length ? row("bad", "open", [`${D.warnings.length} times something is saved or fails, and the program's own log doesn't tell of it: `, el("span.small", {}, D.warnings.map((w) => w.split(": ")[0]).join(", "))]) : "",
    !all.length ? row("soft", "open", "No walkthrough has run yet, so nobody knows which files they go through") : D.unseen.length ? row("bad", "open", el("details", {}, el("summary", {}, `No walkthrough that ran goes through ${many(D.unseen.length, "file")} with code, so nothing is shown of them`), el("p.small", { style: "margin-top:6px" }, D.unseen.join(", ")))) : "",
    unbuilt.length ? row("soft", "open", `Not built yet: ${unbuilt.map((x) => x.name).join(", ")}`) : "")];
}
/** When and with what this was measured, and what it can't tell. */
function basis() {
  const m = H().measured, places = Object.values(Object.assign({}, ...Object.values(H().parts).map((p) => p.places))), tried = places.filter((p) => p.fault?.did), missed = tried.filter((p) => !p.fault.by); const waits = places.filter((p) => p.tests.length && !p.fault).length;
  return [el("p", {}, `${H().tests.length} tests ran, ${H().tests.filter((t) => t.fakes.length).length} of them with a stand-in, ${m.when}, at commit ${m.commit}${m.changed ? " with changes that aren't committed" : ""}. `, tried.length ? `${tried.length} places were then broken in a copy, one at a time. Tests noticed ${tried.length - missed.length}, ${tried.filter((p) => p.fault.fakes.length).length} of them with a stand-in in place of a real part, and missed ${missed.length}.` : "Nothing was broken on purpose yet."),
    waits ? el("p.warn", { style: "margin-top:8px" }, `Not finished: ${waits} places that tests go to were not broken yet. They count as open.`) : "",
    m.gone?.length ? el("p.warn", { style: "margin-top:8px" }, `${m.gone.length} tests ran with older code, so they don't count until they run again.`) : "",
    el("details.soft.small", { style: "margin-top:6px" }, el("summary", {}, "What this can't tell"), el("ul", {}, ["A program finds the places by the names that the code uses. What goes by another name is missed.", "One fault was tried at each place. A test that notices one fault may miss another.", "A fault that nobody notices can be harmless, because another check does the same job.", "It says whether a question was thought of, not whether the answer is a good one."].map((x) => el("li", {}, x))))];
}
function healthPage() {
  const asks = Object.entries(H()?.asks || {}), parts = Object.entries(H()?.parts || {}).filter(([id]) => !/\.\w+$/.test(id)).sort(([, a], [, b]) => b.attention.length - a.attention.length || a.proven / a.of - b.proven / b.of);
  const press = (what, says) => (D.live ? el("button.main", { disabled: !!busy, on: () => ask(what) }, says) : "");
  if (!measured()) return [el("h1", {}, D.layout.names.health), claimed(), el("p", { style: "margin:8px 0 14px" }, "Not measured yet, so there is nothing to show. Measuring runs all tests once and notes where each of them goes."), press({ measure: true }, "Run all tests")];
  const bad = parts.filter(([, h]) => h.attention.length);
  return [el("div.head", {}, el("div", {}, el("h1", {}, outdated() && parts.some(([, h]) => unsure(h)) ? `${parts.filter(([, h]) => unsure(h)).length} of ${parts.length} parts have to be measured again` : `${bad.length} of ${parts.length} parts need attention`), basis()), el("div", { style: "display:flex;gap:8px" }, press({ measure: true }, "Run all tests again"))),
    claimed(), el("div.card", { style: "padding:14px 18px;overflow-x:auto" }, el("table.heat", {}, el("tr", {}, el("th", {}, "Part"), el("th", {}, "Proven"), asks.map(([, a]) => el("th", { title: a.asks }, el("span", {}, a.name)))),
      parts.map(([id, h]) => el("tr", {}, el("td", {}, el("button.more", { on: () => goHealth(id) }, D.stations[id].name)), el("td", {}, el(`b.${colour(h)}`, {}, `${h.proven} of ${h.of}`)),
        asks.map(([q]) => { const a = h.asks.find((x) => x.id === q); return el(`td${a ? `.${stateOf(a.state)[1]}` : ""}`, {}, a ? el("button", { "aria-label": `${D.stations[id].name}, ${H().asks[q].name}: ${stateOf(a.state)[2]}`, on: () => { at.ask = q; goHealth(id); } }, stateMark(a.state)) : ""); })))),
      el("div.key2", {}, Object.entries(STATE).map(([k, s]) => el("span", { title: s[3] }, stateMark(k), ` ${s[2]}`)), el("span.soft", {}, "Empty: this kind of part doesn't have to answer it")))];
}

/** One place in the code that deals with a question: what it does, who was there, what happened when it broke. */
function placeRow(p) {
  const f = p.fault, set = Object.entries(p.set).filter(([k]) => !k.startsWith("_") || !(k.slice(1) in p.set)).map(([k, v]) => `${words(k)} is ${v}`), text = H().files[p.file].split("\n");
  const found = f?.by && H().tests.find((t) => t.id === f.by);
  return el("div.place", {}, el("div", {}, stateMark(!p.tests.length ? "untested" : !f?.did ? "tested" : !f.by ? "weak" : f.fakes.length ? "fake" : "proven"), el("span", {}, " ", el("b", {}, `${p.fn} `), p.says, set.length ? el("span.soft", {}, `, ${set.join(", ")}`) : "", " ",
      el("button.src.code", { on: () => panel(el("p.soft", {}, "From the code"), el("h2", {}, p.fn), el("p", {}, `${p.file}, line ${p.line}`), listing(text.slice(Math.max(0, p.line - 9), p.end + 8).join("\n"), Math.max(1, p.line - 8), new Set(Array.from({ length: p.end - p.line + 1 }, (_, i) => p.line + i)))) }, "from the code"))),
    el("p.soft.small", {}, p.tests.length ? el("button.more.small", { style: "margin:0", on: () => tests(`Tests that went to ${p.fn}`, p.tests) }, `${p.tests.length} tests go here`) : el("span.bad", {}, "No test goes here"), ". ",
      !p.tests.length ? "" : !f ? "Not broken on purpose yet." : !f.did ? "It could not be broken on purpose: its tests don't pass in a copy of the project." : f.by ? [`Broken on purpose: ${f.did}. `, el("b.good", {}, "Noticed"), " by ", found ? testLink(found) : f.by, "."] : [`Broken on purpose: ${f.did}. `, el("b.warnt2", {}, `All ${f.tests} tests still passed.`)],
      p.told ? "" : " No log line in this function."));
}
const testLink = (t) => el("button.more.small", { style: "margin:0", on: () => testPanel(t) }, t.says);
const testRow = (t, how) => el("div.place", {}, el("div", {}, el(`span.${t.result === "passed" ? "good" : "bad"}`, { title: t.result }, icon(t.result === "passed" ? "past" : "close")), el("span", {}, " ", testLink(t), el("span.soft.small", {}, ` ${t.rule || "no rule"}, ${t.took < 1 ? `${Math.round(t.took * 1000)} ms` : `${t.took.toFixed(1)} s`}${how ? `. ${CLOSE[how]}` : ""}`))));
const tests = (title, list) => panel(el("p.soft", {}, "Seen in the run of all tests"), el("h2", {}, title), el("div", { style: "margin-top:12px" }, some(list.map((i) => testRow(H().tests[i])), 25)));
/** One test: its code, its level, and every part that it goes through. */
function testPanel(t) {
  const i = H().tests.indexOf(t), parts = Object.entries(H().parts).filter(([id]) => !/\.\w+$/.test(id)).map(([id, h]) => [id, h.tests.find(([n]) => n === i)?.[1]]).filter(([, how]) => how), level = H().levels[t.level];
  const s = D.scenarios.findIndex((x) => x.file === t.file), r = s < 0 ? -1 : D.scenarios[s].routes.findIndex((x) => x.test === t.id);
  panel(el("p.soft", { title: level?.means }, `Test: ${level?.name || "no level"}`), el("h2", {}, t.says), el("p", {}, el(`b.${t.result === "passed" ? "good" : "bad"}`, {}, cap(t.result)), ` in ${t.took} s. ${t.file}, line ${t.line}.${t.rule ? ` It is named after rule ${t.rule}.` : ""}${t.fakes.length ? ` It puts these in the place of something real: ${t.fakes.join(", ")}.` : ""}`),
    r >= 0 ? el("button.main", { style: "margin-top:10px", on: () => { shut(); go({ view: "play", scenario: s, route: r, step: 0 }); } }, "Play it") : "",
    el("h3", {}, `Parts it goes through (${parts.length})`), el("ul", {}, parts.map(([id, how]) => el("li", {}, el("button.more", { style: "margin:0", on: () => goHealth(id) }, D.stations[id].name), el("span.soft.small", {}, ` ${CLOSE[how]}`)))),
    el("h3", {}, "Its code"), listing(H().files[t.file].split("\n").slice(t.span[0] - 1, t.span[1]).join("\n"), t.span[0], new Set()));
}
function askRow(id, a) {
  const q = H().asks[a.id], h = healthOf(id), s = stateOf(a.state);
  return el("details.ask", { open: at.ask === a.id }, el("summary", {}, stateMark(a.state), el("b", {}, q.name), el("span", {}, q.asks), el(`span.${s[1]}.state`, {}, s[2])),
    el("div.inner", {}, el("p.soft.small", {}, a.why ? `The project says why: ${a.why}` : s[3]),
      a.promises.length ? [el("h3", {}, "What the document says"), a.promises.map((p) => el("p", {}, p.says, " ", src("person", p.file, p.line), p.rule ? el("span.soft.small", {}, ` Rule ${p.rule}, `, p.tests.length ? el("button.more.small", { style: "margin:0", on: () => tests(`Tests of rule ${p.rule}`, p.tests) }, `${p.tests.length} tests are named after it`) : el("span.bad", {}, "no test is named after it")) : ""))] : "",
      a.places.length ? [el("h3", {}, `What the code does (${a.places.length} ${a.places.length > 1 ? "places" : "place"})`), some(a.places.map((p) => h.places[p]).sort((x, y) => (x.fault?.by ? 1 : 0) - (y.fault?.by ? 1 : 0)).map(placeRow), 8)] : ""));
}
function partPage() {
  const id = at.part, p = D.stations[id], h = healthOf(id);
  if (!p) return [el("h1", {}, "There is no such part")];
  const levels = Object.entries(H()?.levels || {}).map(([k, l]) => [k, l, (h?.tests || []).filter(([i]) => H().tests[i].level === k)]).filter(([, , t]) => t.length);
  const ranks = Object.keys(CLOSE);
  return [el("div.head", {}, el("div", {}, el("p.soft", {}, D.areas[p.area]?.name), el("h1", {}, glyph(id), p.name), el("p", {}, p.job), h?.does.length ? el("p.soft", {}, h.does.map((d) => H().does[d].means).join(" ")) : ""),
      D.live && h?.left ? el("button.main", { disabled: !!busy, on: () => ask({ break: id }) }, `Break ${h.left} places, and see`) : ""),
    !h ? el("div.card.room", {}, measured() ? "Nothing to measure here: this part has no code of its own." : ["Not measured yet. ", el("button.more", { on: () => goHealth() }, "Go to Health")]) : [
      el("div.card.room", {}, el("p.big", {}, el(`span.${colour(h)}`, {}, count(h))), unsure(h) ? el("p.soft", {}, "The code changed since its tests were measured. Run all tests again to know.") : h.attention.length ? el("p", {}, el("b.bad", {}, "Needs attention: "), `${h.attention.map((q) => H().asks[q].name.toLowerCase()).join(", ")}. Without a proven answer, data or trust can be lost.`) : el("p.soft", {}, "Every question about data and trust has a proven answer.")),
      el("h2.sect", {}, "How it copes"), el("div.card", { style: "margin-top:10px;padding:4px 18px" }, h.asks.map((a) => askRow(id, a))),
      el("h2.sect", {}, unsure(h) ? "No test of this part ran with the code as it is now" : `All ${h.tests.length} tests of this part, by level`), levels.map(([, l, t]) => el("div.card.room", {}, el("h3", {}, `${l.name} (${t.length})`), el("p.soft.small", {}, l.means), some(t.sort((a, b) => ranks.indexOf(a[1]) - ranks.indexOf(b[1])).map(([i, how]) => testRow(H().tests[i], how)), 6))),
      p.rules.some((q) => !q.tests) ? [el("h2.sect", {}, "Rules without a test"), el("div.card.room", {}, p.rules.filter((q) => !q.tests).map((q) => el("p", {}, el("b", {}, `${q.id} `), q.says, " ", src("person", q.file, q.line))))] : ""]];
}
