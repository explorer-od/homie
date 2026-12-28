// ---- a change: the verdict first, then before and after, the lines, the rules and the tests

const SOURCES = { you: ["person", "From the request"], rule: ["person", "From a rule"], code: ["code", "From the code"], assumed: ["assumed", "Assumed: check it"], "": ["assumed", "No source"] };
const sourced = (x) => el(`span.src.${SOURCES[x.source][0] === "assumed" ? "guess" : SOURCES[x.source][0]}`, { title: x.from || SOURCES[x.source][1] }, x.source === "you" ? "asked for" : x.source === "rule" ? `rule ${x.from}` : x.source === "code" ? "from the code" : x.source === "assumed" ? "assumed" : "no source");
const bare = (says) => says.replaceAll("`", "");
const many = (n, one, more = `${one}s`) => `${n.toLocaleString("en")} ${n === 1 ? one : more}`;
const pill = (tone, says, title) => el(`span.pill.${tone}`, { title }, says);
/** How a change left a walkthrough. The order is the order of the list. */
const WALK = {
  fails: ["bad", "Now fails", "It fails with the new code, and did not with the old"],
  broken: ["bad", "Fails on both", "It fails on the old and on the new code, so it proves nothing about either"],
  skipped: ["warn", "Now skipped", "The new code skips it, and the old code did not. So nothing says whether it still works"],
  differs: ["warn", "Ends differently", "The answer, what is there afterwards, or how the test ends is different"],
  inside: ["warn", "Same end, another way", "It ends as before, but a step, a value between parts or the log is different"],
  new: ["main", "New", "Only the new code plays it"],
  gone: ["bad", "Gone", "Only the old code played it"],
  runs: ["main", "Same end, changed code", "It runs a changed line or reads a changed file, and ends as before"],
  varies: ["soft", "Differs run to run", "Both versions can end either way, so it says nothing about the change"],
  unseen: ["soft", "Nothing recorded", "It passed on both, but ran none of the project's code. So there are no steps to compare"],
  notrun: ["soft", "Not compared", "It passed with neither version, or it needs someone to type, so it says nothing about the change"],
  same: ["soft", "Untouched", "It ran no changed line and nothing about it is different"],
};
const AFFECTED = ["fails", "broken", "skipped", "differs", "inside", "new", "gone", "runs"];
const CHANGED = ["fails", "broken", "skipped", "differs", "new", "gone"];
const review = () => D.review;
const walksOf = () => review().walks || [];

// ---- what a person has already looked at. It stays in this browser.

const seenKey = () => `tellback:${D.name}:${review().base}:${review().head}`;
let seen = null, seenFor = "";
function looked() {
  if (seenFor !== seenKey()) {
    seenFor = seenKey();
    try { seen = new Set(JSON.parse(localStorage.getItem(seenFor) || "[]")); } catch { seen = new Set(); }
  }
  return seen;
}
function tick(id, value) {
  value ? looked().add(id) : looked().delete(id);
  try { localStorage.setItem(seenFor, JSON.stringify([...looked()])); } catch { /* a page shown inside another page may keep nothing */ }
}
function checkbox(id, label, then) {
  const input = el("input.tick", { type: "checkbox", "aria-label": label, title: "Mark as looked at", checked: looked().has(id) });
  input.addEventListener("click", (e) => e.stopPropagation());
  input.addEventListener("change", () => (tick(id, input.checked), then?.()));
  return input;
}

// ---- small helpers for differences

/** Marks the words of one text that the other doesn't have. */
function words2(was, now) {
  const split = (t) => String(t).split(/(\s+|[^\w\s])/).filter(Boolean), a = split(was), b = split(now);
  if (a.length > 300 || b.length > 300) return [was, now];
  const long = Array.from({ length: a.length + 1 }, () => new Array(b.length + 1).fill(0));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) long[i][j] = a[i] === b[j] ? long[i + 1][j + 1] + 1 : Math.max(long[i + 1][j], long[i][j + 1]);
  const left = [], right = [];
  let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) { left.push(a[i]); right.push(b[j]); i++; j++; }
    else if (j >= b.length || (i < a.length && long[i + 1][j] >= long[i][j + 1])) left.push(el("del", {}, a[i++]));
    else right.push(el("ins", {}, b[j++]));
  }
  return [left, right];
}
/** "3, 5-7" as the numbers 3, 5, 6 and 7. */
const spans = (text) => new Set((text || "").split(", ").flatMap((s) => { const [a, b = a] = s.split("-").map(Number); return a ? Array.from({ length: b - a + 1 }, (_, i) => a + i) : []; }));
/** The hunks of one file's change, each line with its number on both sides. */
function hunksOf(patch) {
  const out = [];
  let at2 = null, a = 0, b = 0;
  for (const line of (patch || "").split("\n")) {
    const head = line.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@(.*)/);
    if (head) { a = +head[1]; b = +head[2]; out.push((at2 = { context: head[3].trim(), lines: [] })); continue; }
    if (!at2 || line.startsWith("\\") || line === "") continue;
    const kind = line[0] === "+" ? "add" : line[0] === "-" ? "del" : "ctx";
    at2.lines.push({ kind, text: line.slice(1), a: kind === "add" ? "" : a++, b: kind === "del" ? "" : b++ });
  }
  return out;
}
/** Lines of a change as rows. A removed line beside its new one shows which words changed. */
function diffRows(lines, unrun = new Set()) {
  const out = [];
  for (let i = 0; i < lines.length;) {
    if (lines[i].kind !== "del") { out.push(diffRow(lines[i], lines[i].text, unrun)); i++; continue; }
    let j = i; while (j < lines.length && lines[j].kind === "del") j++;
    let k = j; while (k < lines.length && lines[k].kind === "add") k++;
    const pairs = Math.min(j - i, k - j), marked = Array.from({ length: pairs }, (_, n) => words2(lines[i + n].text, lines[j + n].text));
    for (let n = i; n < j; n++) out.push(diffRow(lines[n], n - i < pairs ? marked[n - i][0] : lines[n].text, unrun));
    for (let n = j; n < k; n++) out.push(diffRow(lines[n], n - j < pairs ? marked[n - j][1] : lines[n].text, unrun));
    i = k;
  }
  return out;
}
function diffRow(line, shown, unrun) {
  const missed = line.kind === "add" && unrun.has(line.b);
  return el(`div.dl.${line.kind}${missed ? ".missed" : ""}`, { title: missed ? "No test runs this line" : undefined }, el("span.ln", {}, String(line.a)), el("span.ln", {}, String(line.b)), el("span.sign", {}, line.kind === "add" ? "+" : line.kind === "del" ? "−" : ""), el("code", {}, line.text ? shown : " "));
}

// ---- the top: one verdict, and every walkthrough at a glance

/** What to look at, with every test that failed when somebody ran it again from this page. */
function todo() {
  const v = review(), known = new Set(v.attention.flatMap((x) => (x.level === "stop" ? [x.why, x.go.id] : [])));
  const failed = Object.entries(v.ran || {}).filter(([id, r]) => r.head?.status === "failed" && !known.has(id));
  return [...failed.map(([id, r]) => ({ level: "stop", says: `“${caseTitle(id)}” failed when you ran it again`, why: r.since ? "The folder has changed since this review" : id, go: walksOf().some((w) => w.test === id) ? { view: "walks", id } : { view: "tests", id } })), ...v.attention];
}
function verdict() {
  const items = todo(), stop2 = items.filter((x) => x.level === "stop").length, check = items.filter((x) => x.level === "check").length;
  if (stop2) return ["bad", `Don't merge yet: ${many(stop2, "thing fails", "things fail")}`];
  if (check) return ["warn", `Look at ${many(check, "thing")} before you merge`];
  return review().quick ? ["warn", "Nothing stands out, but the tests weren't run"] : ["good", "Nothing needs a second look"];
}
function counts() {
  const all = walksOf(), n = (...s) => all.filter((w) => s.includes(w.status)).length;
  const changed = n(...CHANGED), alike = all.length - changed - n("notrun", "varies", "unseen");
  const head = changed ? `${changed} of ${many(all.length, "walkthrough")} end differently` : alike === all.length ? `All ${all.length} walkthroughs end as before` : `${alike} of ${all.length} walkthroughs end as before`;
  return [head, n("inside") ? `${n("inside")} ${n("inside") === 1 ? "gets" : "get"} there another way` : "", n("runs") ? `${n("runs")} ${n("runs") === 1 ? "runs changed code and ends" : "run changed code and end"} the same` : "", n("same") ? `${n("same")} untouched` : "", n("varies") ? `${n("varies")} ${n("varies") === 1 ? "differs" : "differ"} from run to run` : "", n("unseen") ? `${n("unseen")} passed without running the project's code` : "", n("notrun") ? `${n("notrun")} not compared` : ""].filter(Boolean).join(". ") + ".";
}
const squares = () => el("div.squares", { "aria-label": "Every walkthrough" }, walksOf().map((w) => el(`button.sq.${w.status}`, { title: `${w.scenario}: ${w.title} · ${WALK[w.status][1]}`, "aria-label": `${w.title}: ${WALK[w.status][1]}`, on: () => openWalk(w.test) })));
function again() {
  const v = review();
  if (!D.interactiveReview) return el("span.soft.small", {}, "A saved copy. To run it again: ", el("code", {}, `python -m tellback review ${v.base} --interactive`));
  return [el("button.ghost", { disabled: !!busy, on: () => ask({ review: true }) }, busy ? "Running…" : "Run again"), el("button.ghost", { disabled: !!busy, title: "Walkthroughs only, no test suite", on: () => ask({ review: true, quick: true }) }, "Quick look")];
}
function hero() {
  const v = review(), [tone, says] = verdict(), first = walksOf().find((w) => AFFECTED.includes(w.status)), more = v.files.reduce((n, f) => n + f.more, 0), less = v.files.reduce((n, f) => n + f.less, 0);
  return el(`section.hero.${tone}`, {},
    el("p.eyebrow", {}, v.name ? el("b", {}, `${v.name} · `) : "", `${v.base} → ${v.head} · ${many(v.files.length, "file")} · `, el("span.good", {}, `+${more}`), " ", el("span.bad", {}, `−${less}`), v.quick ? [" · ", pill("warn", "quick look")] : ""),
    el("h1", {}, el("i.dot"), says),
    el("p.soft", {}, counts()),
    squares(),
    el("div.actions", {}, first ? el("button.main", { on: () => (openWalk(first.test), playDiff()) }, "Show me what changed") : "", el("button.ghost", { on: copySummary }, "Copy summary"), again()));
}
function summaryText() {
  const v = review(), out = [`## Review of ${v.name || v.head} against ${v.base}`, "", `**${verdict()[1]}.** ${counts()}`, ""];
  for (const x of todo()) out.push(`- [${looked().has(x.says) ? "x" : " "}] ${x.says}`);
  out.push("", "Not checked:", ...v.ledger.filter((x) => !x.done).map((x) => `- ${x.says}`), "", `_Made by Tellback, ${v.when}. A tick means that the reader marked it as looked at._`);
  return out.join("\n");
}
function copy(text, said = "Copied") {
  const shown = () => { const area = el("textarea.copybox", { rows: 18, readonly: true }); area.value = text; panel(el("h2", {}, "Copy this"), area); area.select(); };
  navigator.clipboard ? navigator.clipboard.writeText(text).then(() => toast(said), shown) : shown();
}
const copySummary = () => copy(summaryText(), "Summary copied");

/** What to type to get this same review again. */
function sameReview() {
  const at2 = review().commits, line = D.layout.commands.review.replace("{base}", at2.base.slice(0, 12)).replace("{head}", at2.head.slice(0, 12)).replace("  ", " ");
  return el("details", { style: "margin-top:10px" }, el("summary", {}, "Run this same review yourself"), at2.head ? "" : el("p.soft.small", {}, "It compares the files in the folder as they are, so it only stays the same while they do."), typed(line));
}

// ---- the tabs

let tab = "overview", ruleAt = "", fileAt = "";
const TABS = {
  overview: ["Overview", () => ""],
  walks: ["Walkthroughs", () => walksOf().filter((w) => AFFECTED.includes(w.status)).length],
  code: ["Code", () => review().files.length],
  rules: ["Rules", () => review().rules.length],
  tests: ["Tests", () => (review().quick ? "–" : review().evidence.head.cases.length)],
};
const PAGES = {
  overview: () => overviewPage(),
  walks: () => walksPage(),
  code: () => codePage(),
  rules: () => rulesPage(),
  tests: () => testDelta(review().evidence),
};
const tabContent = () => [PAGES[tab]()].flat(9).filter(Boolean);
function openTab(name) {
  tab = TABS[name] ? name : "overview";
  if (at.view !== "review") return go({ view: "review" });
  stopDiff();
  const body = $(".tabbody");
  for (const b of document.querySelectorAll(".seg button")) b.setAttribute("aria-selected", String(b.dataset.tab === tab));
  if (body) fill(body, ...tabContent());
}
function reviewPage() {
  if (!review().walks) return el("p.soft", {}, "An older Tellback made this review. Run it again.");
  return [hero(), el("div.seg", { role: "tablist" }, Object.entries(TABS).map(([k, [says, n]]) => el("button", { role: "tab", "data-tab": k, "aria-selected": String(k === tab), on: () => openTab(k) }, says, n() === "" ? "" : el("span.n", {}, String(n()))))), el("div.tabbody", {}, tabContent())];
}

// ---- overview: what to look at, and what the page rests on

function follow(to) {
  if (to.view === "walks" && to.id) return openWalk(to.id);
  if (to.view === "code") fileAt = to.id;
  if (to.view === "rules") ruleAt = to.id;
  openTab(to.view);
  document.querySelector("[data-focus]")?.scrollIntoView({ block: "center" });
}
const LEVEL = { stop: ["bad", "Stop"], check: ["warn", "Check"], know: ["soft", "Note"] };
function todoList() {
  const items = todo(), progress = el("div.progress", {}, el("i"), el("span.small.soft"));
  const update = () => {
    const done = items.filter((x) => looked().has(x.says)).length;
    progress.firstChild.style.setProperty("--done", `${items.length ? (100 * done) / items.length : 100}%`);
    progress.lastChild.textContent = !items.length ? "" : done === items.length ? "All looked at" : `${done} of ${items.length} looked at`;
  };
  update();
  const row = (x) => el("li.todo", {}, checkbox(x.says, `Looked at: ${x.says}`, update), el("button.todoBody", { on: () => follow(x.go) }, pill(...LEVEL[x.level]), el("span", {}, el("b", {}, x.says), x.why ? el("span.soft.small.why", {}, cut(x.why, 160)) : ""), el("span.soft", {}, "›")));
  return el("section.card.pad", {}, el("div.line", {}, el("h2", {}, "Look at these, in this order"), progress),
    items.length ? el("ul.todos", {}, some(items.map(row), 8)) : el("p.soft", {}, "Nothing stands out. The walkthroughs are still worth a minute."));
}
function whereChanged() {
  const most = Math.max(1, ...review().parts.map((p) => p.code + p.tests + p.words));
  const bar = (p) => { const all = p.code + p.tests + p.words; return el("button.barRow", { title: `${p.code} lines of code, ${p.tests} of tests, ${p.words} other`, on: () => follow({ view: "code", id: p.files[0] }) }, el("span", {}, D.stations[p.id]?.name || p.id), el("span.bars", {}, el("span", { style: `width:${Math.max(4, (100 * all) / most)}%` }, ["code", "tests", "words"].map((k) => el(`i.${k}`, { style: `flex:${p[k]} 1 0` })))), el("span.soft.small", {}, String(all))); };
  return el("section.card.pad", {}, el("h2", {}, "Where it changed"), some(review().parts.map(bar), 8), el("p.soft.small.legend", {}, el("i.code"), "code ", el("i.tests"), "tests ", el("i.words"), "other"));
}
/** Where the change touches the system, on the same picture as the first page. */
const touched = () => (review().parts.some((p) => D.stations[home2(p.id)]) ? [el("h2.sect", {}, "Where it touches the system"), wholePicture("changed")] : "");
function overviewPage() {
  return el("div.cols", {}, el("div", {}, todoList(), touched()), el("div", {},
    el("section.card.pad", {}, el("h2", {}, "What this rests on"), el("ul.ledger", {}, review().ledger.map((x) => el(`li${x.done ? ".done" : ""}`, {}, icon(x.done ? "past" : "open"), el("span", {}, x.says)))), sameReview()),
    whereChanged()));
}

// ---- code: every changed line, and whether anything ran it

const careful = (part) => D.areas[D.stations[part]?.area]?.careful;
const partOf = (file) => review().parts.find((p) => p.files.includes(file))?.id || "";
/** The files to read first: untested lines, then code where a mistake costs most, then code. */
function ranked() {
  const role = new Map((D.inventory || []).map(([f, , r]) => [f, r]));
  const score = (f) => (review().unrun[f.file] ? 8 : 0) + (role.get(f.file) === "runtime" ? 4 + (careful(partOf(f.file)) ? 2 : 0) : role.get(f.file) === "tests" ? 1 : 2);
  return [...review().files].sort((a, b) => score(b) - score(a) || b.more + b.less - a.more - a.less);
}
function walksThrough(file) {
  const name = file.split("/").at(-1);
  return walksOf().filter((w) => w.why.includes(`reads ${name}`) || [...w.after, ...w.before].some((s) => s.changed[file]));
}
function fileBody(f, through, unrun) {
  const hunks = hunksOf(review().patches[f.file]);
  return [through.length ? el("p.through.small", {}, "Runs in: ", through.slice(0, 6).map((w) => el("button.more", { on: () => openWalk(w.test) }, w.title)), through.length > 6 ? ` and ${through.length - 6} more` : "") : "",
    hunks.length ? some(hunks.map((h) => el("div.hunk", {}, h.context ? el("div.ctxline", {}, h.context) : "", diffRows(h.lines, unrun))), 6) : el("p.soft.small.padx", {}, "No lines to show: the file only has another name, or it isn't text.")];
}
function fileBlock(f, open2) {
  const unrun = spans(review().unrun[f.file]), through = walksThrough(f.file), part2 = partOf(f.file), body = el("div");
  const head = el("summary", {}, checkbox(`file:${f.file}`, `Looked at ${f.file}`), el("span.path", {}, f.file),
    careful(part2) ? pill("warn", "careful part", "A mistake here reaches who may do what, or what is kept") : "",
    unrun.size ? pill("bad", `${many(unrun.size, "line")} no test runs`) : "",
    through.length ? pill("main", many(through.length, "walkthrough")) : "",
    el("span.small.nums", {}, el("span.good", {}, `+${f.more}`), " ", el("span.bad", {}, `−${f.less}`)));
  const block = el("details.file", { "data-focus": fileAt === f.file ? "" : undefined }, head, body);
  const paint = () => { if (!body.firstChild && block.open) fill(body, ...fileBody(f, through, unrun)); };
  block.addEventListener("toggle", paint);
  if (open2 || fileAt === f.file) { block.open = true; paint(); }
  return block;
}
/** The first of many, and a button for the rest, so a huge change opens at once. */
function firstOf(items, most, make) {
  const shown = items.slice(0, most).map(make);
  return items.length > most ? [...shown, el("button.ghost", { on: (e) => e.target.replaceWith(...items.slice(most).map((x, i) => make(x, i + most))) }, `Show ${items.length - most} more`)] : shown;
}
function codePage() {
  const files = ranked(), filter = el("input.filter", { type: "search", placeholder: "Filter files", "aria-label": "Filter files" }), list = el("div");
  const paint = () => fill(list, ...firstOf(files.filter((f) => f.file.toLowerCase().includes(filter.value.toLowerCase())), 40, (f, i) => fileBlock(f, i === 0 && !fileAt)));
  filter.addEventListener("input", paint);
  paint();
  const all = () => { const open2 = [...list.querySelectorAll("details.file")].some((d) => !d.open); for (const d of list.querySelectorAll("details.file")) d.open = open2; };
  return [el("div.line.tools", {}, el("p.soft.small", {}, "Riskiest first: lines that no test runs, then parts where a mistake costs most."), el("span.grow"), filter, el("button.ghost", { on: all }, "Open or close all")), list];
}

// ---- rules: what the change promises, and what was asked

function ruleFlag(r) {
  if (r.is === "removed") return "";
  if (r.tests === null) return pill("soft", "tests not run");
  if (!r.tests.length) return pill("bad", "no test");
  if (r.is === "changed" && !r.test_changed) return pill("warn", "same tests as before");
  return pill(r.tests.every(([, s]) => s === "passed") ? "good" : "bad", many(r.tests.length, "test"));
}
function ruleCard(r) {
  const [was, now] = r.is === "changed" ? words2(r.was, r.now) : [r.was, r.now], tone = { added: "good", changed: "warn", removed: "bad" }[r.is];
  return el("article.card.pad.rule", { "data-focus": ruleAt === `${r.component}/${r.key}` ? "" : undefined }, el("div.line", {}, pill(tone, r.is), el("b", {}, r.key), el("span.soft", {}, r.name), el("span.grow"), ruleFlag(r)),
    el("div.two", {}, el("div", {}, el("h3", {}, "Before"), el("p", {}, r.was ? was : el("span.soft", {}, "No such rule"))), el("div", {}, el("h3", {}, "Now"), el("p", {}, r.now ? now : el("span.soft", {}, "Taken out")))),
    r.tests?.length ? el("details.small", {}, el("summary", {}, "Tests that show it"), r.tests.map(([id, s]) => el("div", {}, el(`span.${s === "passed" ? "good" : "bad"}`, {}, icon(s === "passed" ? "past" : "close")), " ", caseTitle(id), el("span.soft.code", {}, ` ${id}`)))) : "");
}
function asked() {
  const v = review(), c = v.change;
  if (!c) return el("section.card.pad", { "data-focus": ruleAt === "note" ? "" : undefined }, el("h2", {}, "What was asked"), el("p", {}, "No change note came with this change, so nothing here can tell whether it is what you meant."), el("p.soft.small", {}, "This draft holds what a program can fill in. Correct it, add your own words, and commit it with the change."), el("pre.draft", {}, el("div", {}, v.note)), el("button.ghost", { on: () => copy(v.note, "Draft copied") }, "Copy the draft"));
  const proofs = (x) => x.tests.map((t) => { const how = v.results[t]; return el(`span.small.${how === "passed" ? "good" : "bad"}`, {}, icon(how === "passed" ? "past" : "close"), ` ${caseTitle(t)}: ${how || "not run"} `); });
  const rows = Object.entries(c.fields).filter(([name]) => name !== "Examples"), doubt = (x) => x.source === "assumed" || !x.source;
  return el("section.card.pad", {}, el("h2", {}, c.title || "What was asked"), el("p.warn.small", {}, "Written down by a person or an AI, and nobody confirmed it. The walkthroughs show what happened."), el("p.big", {}, `“${c.request}”`),
    c.examples.length ? el("table", {}, heads("", "Given", "When", "Then", "Shown by"), c.examples.map((x) => el("tr", {}, el("td", {}, icon(x.kind)), el("td", {}, x.given), el("td", {}, x.when), el("td", {}, bare(x.then), " ", sourced(x)), el("td", {}, proofs(x))))) : "",
    rows.map(([name, lines]) => [el("h3", {}, name), [...lines].sort((a, b) => doubt(b) - doubt(a)).map((x) => el("p", {}, bare(x.says), " ", sourced(x), " ", proofs(x)))]));
}
function checksCard() {
  const v = review(), place = (a) => { const f = a.fault; return el("p", {}, pill(a.is === "gone" ? "bad" : f?.by ? "good" : "warn", a.is === "gone" ? "gone" : f?.by ? "noticed" : "not noticed"), " ", el("b", {}, a.fn), ` ${a.says} `, el("span.code.soft", {}, `${a.file}:${a.line}`)); };
  return v.asks.length ? el("section.card.pad", {}, el("h2", {}, "Checks in the code that changed"), el("p.soft.small", {}, "Each new one was broken on purpose in a copy, to see whether a test notices."), some(v.asks.map(place), 8)) : "";
}
function rulesPage() {
  const v = review();
  return [v.rules.length ? v.rules.map(ruleCard) : el("p.card.pad.soft", {}, "No rule was added, reworded or removed. If something behaves differently, ask which rule says it should."),
    asked(), boundaryDiagram(v), checksCard(), v.quick ? "" : requirements(v)];
}
function boundaryDiagram(v) {
  const changed = new Set(v.parts.map((p) => p.id)), names = (id) => D.stations[id]?.name || id;
  const badge = (id) => el("button.peer", { "data-edited": changed.has(id), title: id, on: () => (D.stations[id] ? part(id) : toast(id)) }, changed.has(id) ? "◆ " : "", names(id));
  const list = (items) => (items || []).flatMap((s) => s.split(/,\s*(?![^()]*\))/)), delta = (a, b) => a.filter((x) => !b.includes(x));
  const show = (label, values, tone) => (values.length ? el("p.small", {}, el(`b.${tone}`, {}, `${label} `), values.join(", ")) : "");
  const cards = [];
  for (const { file } of v.files) {
    const before = v.priorBoundaries?.[file], after = D.boundaries?.[file];
    if (!after && !before?.source) continue;
    const now = after || before, peers = after?.consumers || [];
    cards.push(el("article.boundary", {}, el("div.line", {}, el("b", {}, names(now.provider)), el("span.code.soft", {}, file)), el("p.small", {}, peers.length ? ["Used by ", peers.map(badge)] : el("span.soft", {}, "No user is declared")),
      show("Now offers", delta(list(after?.provides), list(before?.provides)), "good"), show("No longer offers", delta(list(before?.provides), list(after?.provides)), "bad"),
      show("New user", delta(peers, before?.consumers || []), "good"), show("No longer used by", delta(before?.consumers || [], peers), "bad")));
  }
  return cards.length ? el("section.card.pad", {}, el("h2", {}, "Who depends on it"), el("p.soft.small", {}, "As the project's own documents declare it. ◆ was changed here."), some(cards, 6)) : "";
}

const RULE_TONE = { Passed: "good", Failed: "bad", Incomplete: "warn", "No result": "soft" };
function requirements(view, component) {
  const records = (view?.requirements || []).filter((r) => !component || component === r.component);
  if (!records.length || view.quick) return "";
  const tests = view.evidence.head.cases, groups = new Map();
  const status = (r) => { const results = r.matches.map(([i]) => tests[i].status); return !results.length ? "No result" : results.includes("failed") ? "Failed" : results.every((x) => x === "passed") ? "Passed" : "Incomplete"; };
  const row = (r) => el("details.caseRow", {}, el("summary", {}, pill(RULE_TONE[status(r)], status(r)), ` ${r.key} ${r.text} `, el("span.soft", {}, `(${r.matches.length})`)), el("p.soft.small", {}, `${r.kind} · ${r.source}`), r.matches.map(([i, names]) => el("div.small", {}, `${tests[i].status} · ${caseTitle(tests[i].id)} · ${names.join(", ")}`, el("div.code.soft", {}, tests[i].id))));
  for (const r of records) (groups.get(r.component) || groups.set(r.component, []).get(r.component)).push(r);
  const count2 = (items, key) => items.filter((r) => status(r) === key).length, list = el("div");
  const filter = el("select", { "aria-label": "Rule status" }, ["All", "No result", "Failed", "Incomplete", "Passed"].map((x) => el("option", {}, x)));
  function refresh() {
    list.replaceChildren();
    for (const [id, items] of groups) {
      const shown = items.filter((r) => filter.value === "All" || status(r) === filter.value);
      if (shown.length) list.append(el("details.caseGroup", { open: !!component || filter.value !== "All" }, el("summary", {}, el("b", {}, D.stations[id]?.name || id), el("span.soft", {}, ` ${count2(items, "Passed")}/${items.length} passed · ${count2(items, "No result")} without a test`)), shown.map(row)));
    }
  }
  filter.addEventListener("change", refresh);
  refresh();
  return el("details.card.pad", { open: !!component }, el("summary", {}, el("b", {}, "Every rule and its tests"), el("span.soft", {}, ` ${records.length} rules · ${count2(records, "Passed")} passed · ${count2(records, "Failed")} failed · ${count2(records, "No result")} without a test`)),
    el("p.soft.small", {}, "New code only. Tests are matched by their names and tags, so a pass shows that the test passed, not that it checks every word."), filter, list);
}

// ---- tests, old and new

function caseTitle(id) {
  const name = id.split("::").at(-1).replace(/^test_([a-z]+\d+_)?/, "").replaceAll("_", " ");
  return (name.charAt(0).toUpperCase() + name.slice(1)).replace("[", " · ").replace(/]$/, "");
}
/** Match full runner IDs. A missing observation is never a pass. */
function paired(e) {
  const rows = [], waiting = new Map();
  for (const b of e.base.cases) { const row = { id: b.id, b }; rows.push(row); (waiting.get(b.id) || waiting.set(b.id, []).get(b.id)).push(row); }
  for (const h of e.head.cases) { const row = waiting.get(h.id)?.shift(); if (row) row.h = h; else rows.push({ id: h.id, h }); }
  const relevant = (r) => [r.b, r.h].some((x) => x?.hits.length || x?.edited), failed = (r) => r.h?.status === "failed", changed = (r) => r.b?.status !== r.h?.status;
  rows.sort((a, b) => failed(b) - failed(a) || changed(b) - changed(a) || relevant(b) - relevant(a) || a.id.localeCompare(b.id));
  return { rows, filters: [["Ran changed code", relevant], ["Failing now", failed], ["Different result", changed], ["Only new", (r) => !r.b], ["Only old", (r) => !r.h], ["Skipped", (r) => r.h?.status === "skipped"], ["All tests", () => true]] };
}
// ---- tests run again from the live page

const RUN_MOST = 50;
let caseQuery = "", caseKind = null;
function runButton(ids, says, walk = false) {
  if (!D.interactiveReview) return "";
  return el("button.ghost.run", { disabled: !!busy, title: walk ? "Plays this test on the old and on the new code" : "Runs on the old and on the new code, as each has the test", on: (e) => (e.preventDefault(), e.stopPropagation(), ask({ run: ids, walk })) }, says);
}
function ranLine(id) {
  const r = review().ran?.[id];
  if (!r) return "";
  const end = (side) => (r[side] ? `${r[side].status}, ${r[side].seconds} s` : "not run");
  return el(`p.small.${r.head?.status === "passed" ? "good" : r.head?.status === "failed" ? "bad" : "soft"}`, {}, `Run from this page. Old: ${end("base")} · New: ${end("head")}${r.since ? ". The folder has changed since this review, so run the review again" : ""}`);
}
function caseRow({ id, b, h }, probe = false) {
  const detail = (name, x) => (!x ? el("p.soft.small", {}, `${name}: not there`) : el("div.small", {}, el("b", {}, `${name}: ${x.status}, ${x.seconds} s`), x.edited ? " · its file changed" : "", x.hits.length ? x.hits.map(([path, lines, child]) => el("div.code", {}, `${path} · lines ${lines}${child ? " (in a program it started)" : ""}`)) : el("div.soft", {}, "Ran no changed line")));
  return el("details.caseRow", { open: !!review().ran?.[id] }, el("summary", {}, pill(h?.status === "failed" ? "bad" : h?.status === "passed" ? "good" : "soft", probe ? h.status : `${b?.status || "—"} → ${h?.status || "—"}`), ` ${caseTitle(id)} `, probe ? "" : runButton([id], "Run")), ranLine(id), el("div.code.soft", {}, id), probe ? "" : detail("Old", b), detail("New", h));
}
function caseList(e) {
  const { rows, filters } = paired(e), list = el("div");
  const search = el("input.filter", { type: "search", placeholder: "Find a test or a changed file", "aria-label": "Find a test" });
  const select = el("select", { "aria-label": "Which tests" }, filters.map(([name, test]) => el("option", {}, `${name} (${rows.filter(test).length})`)));
  search.value = caseQuery;
  select.selectedIndex = caseKind ?? (rows.some(filters[1][1]) ? 1 : 0);
  function show(most = 15) {
    const q = search.value.toLowerCase().trim();
    const found = rows.filter(filters[select.selectedIndex][1]).filter((r) => [r.id, caseTitle(r.id), ...[r.b, r.h].flatMap((x) => x?.hits.map((hit) => hit[0]) || [])].some((t) => t.toLowerCase().includes(q)));
    const all = found.length > 1 && found.length <= RUN_MOST ? runButton(found.map((r) => r.id), `Run these ${found.length}`) : "";
    fill(list, el("div.line", {}, el("p.soft.small", {}, `${Math.min(most, found.length)} of ${many(found.length, "test")}`), el("span.grow"), all), found.slice(0, most).map((r) => caseRow(r)), found.length > most ? el("button.ghost", { on: () => show(found.length) }, `Show all ${found.length}`) : "");
  }
  search.addEventListener("input", () => ((caseQuery = search.value), show()));
  select.addEventListener("change", () => ((caseKind = select.selectedIndex), show()));
  show();
  return { controls: [select, search], list };
}
function download(e) {
  const { base, head, when } = review(), url = URL.createObjectURL(new Blob([JSON.stringify({ base, head, when, evidence: e }, null, 2)], { type: "application/json" }));
  el("a", { href: url, download: `test-evidence-${head}.json` }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function testDelta(e) {
  if (review().quick) return el("section.card.pad", {}, el("h2", {}, "The tests were not run"), el("p", {}, "A quick look plays the walkthroughs only. Run a full review to compare both test suites."), D.interactiveReview ? el("button.main", { disabled: !!busy, on: () => ask({ review: true }) }, "Run the tests") : "");
  const n = (side, status) => side.cases.filter((x) => !status || x.status === status).length;
  const tile = ([label, status]) => { const d = n(e.head, status) - n(e.base, status); return el("div.tile", {}, el("span.small.soft", {}, label), el("strong", {}, `${n(e.base, status)} → ${n(e.head, status)}`), el("span.small.soft", {}, d ? `${d > 0 ? "+" : ""}${d}` : "Unchanged")); };
  const problem = e.probe && n(e.probe, "failed"), { controls, list } = caseList(e);
  return el("section.card.pad", {}, e.base.complete && e.head.complete ? "" : el("p.warn", {}, "A run stopped early. The counts hold only what came back."),
    el("div.tiles", {}, [["Tests", ""], ["Passed", "passed"], ["Failed", "failed"], ["Skipped", "skipped"]].map(tile)),
    e.probe ? el("div.probe", {}, el("h3", {}, "A reviewer's own tests, on the new code"), el(problem || !e.probe.complete ? "p.bad" : "p", {}, `${problem} of ${n(e.probe)} failed. Not counted above.${e.probe.complete ? "" : " The run stopped early."}`), e.probe.cases.map((h) => caseRow({ id: h.id, h }, true))) : "",
    el("div.line.tools", {}, controls, el("button.ghost", { on: () => download(e) }, "Download JSON")), list,
    el("details.soft.small", {}, el("summary", {}, "What these numbers can't tell"), [e.base, e.head].map((x, i) => el("p", {}, `${i ? "New" : "Old"}: ${x.complete ? "finished" : "stopped early"}, ${x.suite.join(", ")}`)), e.borrowed.length ? el("p.warn", {}, `Today's .tellback lists were lent to the ${e.borrowed.join(" and ")} code.`) : "", el("p", {}, "A test with the same name can check something else now. Running a line doesn't mean that the test checks it.")));
}

// ---- where the project stands, on the first page

function branchRow(b) {
  const command = `python -m tellback review ${review().base} ${b.name}`;
  return el("div.branch", {}, el("div.grow", {}, el("b", {}, b.name), el("span.soft.small", {}, ` ${b.when.slice(0, 10)}${b.unread ? " · not looked into, because so many branches are newer" : ` · ${many(b.commits, "commit")} · ${many(b.files, "file")} · ${b.parts.slice(0, 4).join(", ")}${b.parts.length > 4 ? ` and ${b.parts.length - 4} more` : ""}`}`), b.shares?.length ? el("div.small.warnt2", {}, `Changes the same files as ${b.shares.slice(0, 3).map(([n, k]) => `${n} (${k})`).join(", ")}${b.shares.length > 3 ? ` and ${many(b.shares.length - 3, "other")}` : ""}`) : ""),
    D.interactiveReview ? [el("button.ghost", { disabled: !!busy, on: () => ask({ branch: b.name, quick: true }) }, "Quick look"), el("button.main", { disabled: !!busy, on: () => ask({ branch: b.name }) }, "Review")] : el("button.ghost", { on: () => copy(command, "Command copied") }, "Copy command"));
}
function branchCard() {
  const waiting = review()?.branches || [];
  return waiting.length ? el("section.card.pad", {}, el("h2", {}, `Waiting on ${many(waiting.length, "branch", "branches")}`), el("p.soft.small", {}, `Branches on this computer with changes that aren't in the base. ${D.interactiveReview ? "Reviewing one runs its code here, so read it first if it isn't yours." : "To review one, run the command that it gives you."}`), some(waiting.map(branchRow), 6)) : "";
}
