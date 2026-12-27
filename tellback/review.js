// ---- a change: what was asked, and what the same tests do with the old and with the new code

const SOURCES = { you: ["person", "From the request"], rule: ["person", "From a rule"], code: ["code", "From the code"], assumed: ["assumed", "Assumed: check it"], "": ["assumed", "No source"] };
const sourced = (x) => el(`span.src.${SOURCES[x.source][0] === "assumed" ? "guess" : SOURCES[x.source][0]}`, { title: x.from || SOURCES[x.source][1] }, x.source === "you" ? "asked for" : x.source === "rule" ? `rule ${x.from}` : x.source === "code" ? "from the code" : x.source === "assumed" ? "assumed" : "no source");
/** The tests that a line names, with how each of them ended just now. */
const bare = (says) => says.replaceAll("`", "");
const proofs = (x) => x.tests.map((t) => { const how = D.review.results[t]; return el(`span.small.${how === "passed" ? "good" : "bad"}`, { style: "margin-right:10px" }, icon(how === "passed" ? "past" : "close"), ` ${t.split("::")[1].replace(/^test_([a-z]+\d+_)?/, "").replaceAll("_", " ")}: ${how || "not run"}`); });
const assumedFirst = (rows) => [...rows].sort((a, b) => (b.source === "assumed" || !b.source) - (a.source === "assumed" || !a.source));

/** One route with the old and the new code, side by side. */
function versions(w) {
  const cell = (name, x) => (x.result === "not run" ? el("div.off", {}, el("h3", {}, name), el("p", {}, "It couldn't run: what this test needs wasn't there")) : el(`div${x.differs || x.result !== "passed" ? ".off" : ""}`, {}, el("h3", {}, name), x.result === "passed" ? el("p", {}, x.ends || "Nothing") : el("p.bad", {}, `The test ${x.result}. ${x.why}`), x.differs ? el("p.bad.small", {}, icon("breaks"), " ", x.differs) : "", x.there ? el("p.soft.small", {}, `Really there afterwards: ${x.there}`) : ""));
  return el("div.card.room", {}, el("h3", {}, wayName(w)), el("div.two", {}, cell("Before", w.was), cell("Now", w.now)),
    w.gone.map((x) => el("p.small", { style: "overflow-wrap:anywhere" }, el("b.bad", {}, "− log "), x)), w.added.map((x) => el("p.small", { style: "overflow-wrap:anywhere" }, el("b.good", {}, "+ log "), x)),
    w.was.ends === w.now.ends && w.was.result === w.now.result && !w.added.length && !w.gone.length ? el("p.soft.small", {}, "The answer is the same. It gets there another way.") : "", walk(w));
}
const wayName = (w) => `${cap(w.scenario)}: ${w.title.charAt(0).toLowerCase() + w.title.slice(1)}`;
const walk = (w, says = D.review.name ? "Walk through it as it is today" : "Walk through it") => { const i = D.scenarios.findIndex((s) => s.routes.some((r) => r.test === w.test)); return i < 0 ? el("span", {}, says) : el("button.more", { on: () => go({ view: "play", scenario: i, route: D.scenarios[i].routes.findIndex((r) => r.test === w.test), step: 0 }) }, says); };
function sixFields(c) {
  const rows = Object.entries(c.fields).filter(([name]) => name !== "Examples");
  return [el("h2.sect", {}, "What was asked, and how it was understood"), el("div.card.room", {}, el("p.warn.small", {}, "These lines were written down, by a person or an AI. Nobody has confirmed them, and they don't show what happened. The runs above do."), el("p.big", {}, `“${c.request}”`),
    c.examples.length ? [el("h3", {}, "Examples"), el("table", {}, heads("", "Given", "When", "Then", "Shown by"), c.examples.map((x) => el("tr", {}, el("td", {}, icon(x.kind)), el("td", {}, x.given), el("td", {}, x.when), el("td", {}, bare(x.then), " ", sourced(x)), el("td", {}, proofs(x)))))] : "",
    rows.map(([name, lines]) => [el("h3", {}, name), assumedFirst(lines).map((x) => el("p", {}, bare(x.says), " ", sourced(x), " ", proofs(x)))]))];
}
function reviewPage() {
  const v = D.review, c = v.change, other = v.ways.filter((w) => w.other), shaky = v.ways.filter((w) => w.varies), same = v.ways.filter((w) => !w.other && !w.varies), all = v.files.reduce((n, f) => n + f.more + f.less, 0);
  const place = (a) => { const f = a.fault; return el("p", {}, stateMark(a.is === "gone" ? "open" : !a.tests.length ? "untested" : f?.by ? "proven" : "weak"), " ", a.is === "gone" ? "Gone: " : "New: ", el("b", {}, a.fn), ` ${a.says}. `, el("span.soft", {}, a.asks.map((q) => H().asks[q]?.name.toLowerCase() || q).join(", "), a.is === "gone" ? "" : !a.tests.length ? ". No test goes here" : f?.by ? `. When it was broken on purpose, a test noticed: ${f.by.split("::").at(-1)}` : `. It was broken on purpose, and all ${a.tests.length} tests still passed`)); };
  const list = (ways) => el("ul", {}, ways.map((w) => el("li", {}, walk(w, wayName(w)))));
  return [v.about ? el("p.warn", {}, v.about) : "", el("p.soft.small", { style: "margin-bottom:10px" }, `Made ${v.when} from commit ${v.head}, compared with ${v.base}. The same tests ran on both. The titles are those of the tests.`),
    el("h1", {}, c?.title || (other.length ? `${other.length} of ${v.ways.length} routes go another way now` : "Nothing goes another way")),
    v.look.length ? el("div.card.room", {}, el("h3", {}, "Look at this first"), v.look.map((x) => el("p", {}, el(`span.${x.kind === "bad" ? "bad" : "warnt2"}`, {}, icon("breaks")), " ", x.says))) : "",
    el("h2.sect", {}, other.length ? `What goes another way now (${other.length} of ${v.ways.length} routes)` : `All ${v.ways.length} routes go the same way as before`), other.map(versions),
    same.length && other.length ? el("details.card.room", {}, el("summary", {}, `${same.length} routes go the same way as before`), list(same)) : "",
    shaky.length ? el("details.card.room", {}, el("summary", {}, `${shaky.length} ${shaky.length > 1 ? "routes differ" : "route differs"} from run to run, so ${shaky.length > 1 ? "they say" : "it says"} nothing about this change`), list(shaky)) : "",
    c ? sixFields(c) : el("p.warn", { style: "margin-top:20px" }, "Missing: what was asked. This change came without the six fields, so nothing here says what somebody wanted, or what was assumed."),
    v.asks.length ? [el("h2.sect", {}, "What it copes with, that is new or gone"), el("div.card.room", {}, some(v.asks.map(place), 8))] : "",
    el("h2.sect", {}, `Where it was changed (${v.files.length} files, ${all} lines)`), el("div.card.room", {}, some(v.parts.map((p) => { const st = D.stations[p.id]; return el("details", {}, el("summary", {}, st ? icon(st.area) : "", el("b", {}, ` ${st?.name || p.id}`), el("span.soft", {}, `: ${[p.code ? `${p.code} lines of code` : "", p.tests ? `${p.tests} of tests` : "", p.words ? `${p.words} of text` : ""].filter(Boolean).join(", ")}`)), el("ul", {}, p.files.map((f) => el("li.code", {}, f)))); }), 10)),
    el("details.soft.small", { style: "margin-top:18px" }, el("summary", {}, "What this page can't tell"), el("ul", {}, ["Whether the request is really what the person said.", "Whether an example proves its line. Open the test and look.", "What no test plays. A change there shows only as changed files.", "Who approved it. That happens where the code is merged."].map((x) => el("li", {}, x))))];
}
