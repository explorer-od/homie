// ---- the player: it always stands at the bottom

let playing = 0, speed = 1, on = false;
const picture = () => (D.layout.walk.pictures.includes(at.picture) ? at.picture : D.layout.walk.pictures[0]);
const every = () => at.every ?? D.layout.walk.steps === "every";
/** The stops of the player: each main step, and those inside the one that you look into. */
function beats() {
  const group = groupOf(at.step);
  return [0, ...route().steps.filter((x) => every() || !x.depth || (group && x.no.startsWith(`${group}.`))).map((x) => x.n), last()];
}
const later = () => beats().find((n) => n > at.step) ?? last(), earlier = () => beats().findLast((n) => n < at.step) ?? 0;
const forth = () => at.step < last() && go({ step: later() }, true), back = () => at.step && go({ step: earlier() });
function stop() { on = false; clearTimeout(playing); track(); }
function play() {
  if (at.step >= last()) go({ step: 0 });
  on = true; next();
}
function next() {
  if (!on) return track();
  if (at.step >= last()) return stop();
  at.step = later(); write(); header(); now();
  travel(() => { if (on) playing = setTimeout(next, (1100 + 24 * (route().steps[at.step - 1]?.says.length || 30)) / speed); });
}
function settle() {
  if (at.view !== "play" || !route()?.steps.length) return;
  picture() === "line" ? paintLine() : settleMap();
}
function travel(then) {
  if (picture() !== "line") return travelMap(then);
  $(".picture").style.setProperty("--pace", `${0.6 / speed}s`);
  paintLine();
  then && setTimeout(then, calm ? 0 : 650 / speed);
}
const segment = (label, items, chosen, pick) => el("div.segment", { role: "group", "aria-label": label }, items.map(([k, says, title]) => el("button", { "aria-pressed": String(k === chosen), title, on: () => pick(k) }, says)));
function track() {
  const box = $(".player");
  if (!box) return;
  const r = route(), all = beats(), i = Math.max(0, all.indexOf(at.step)), forks = leaving(), apart = diffNow(r), deep = r.steps.some((x) => x.depth);
  const name = (n) => { const x = r.steps[n - 1]; return x ? `${x.no} ${D.stations[x.station].name}` : n ? "The answer" : "The start"; };
  const line = el("input", { type: "range", min: 0, max: all.length - 1, value: i, "aria-label": "Step", "aria-valuetext": name(at.step), style: `--done:${(100 * i) / (all.length - 1)}%` });
  line.addEventListener("input", () => { stop(); go({ step: all[+line.value] }); $(".player input")?.focus(); });
  const marks2 = all.flatMap((n, j) => { const x = r.steps[n - 1], kind = !x ? "" : x.raised ? "broke" : apart[x.no] ? "apart" : forks[n] ? "fork" : ""; return kind ? el(`i.${kind}`, { style: `left:${(100 * j) / (all.length - 1)}%`, title: `${name(n)}: ${{ broke: "it fails here", apart: "different from the old code", fork: "it can go another way" }[kind]}` }) : []; });
  const pick = el("select", { "aria-label": "Speed" }, [0.5, 1, 2, 4].map((v) => el("option", { value: v, selected: v === speed }, `${v}×`)));
  pick.addEventListener("change", () => (speed = +pick.value));
  const had = document.activeElement?.closest?.(".player [data-key]")?.dataset.key;
  fill(box, deep ? segment("How many steps", [["main", "Main steps", "One stop for each main step"], ["every", "Every step", "Also stop at each step inside"]], every() ? "every" : "main", (k) => { stop(); at.every = k === "every"; if (k === "main" && groupOf(at.step)) go({ step: headOf(at.step).n }); else track(); }) : el("span"),
    el("div.scrub", {}, el("button.ghost.key", { "data-key": "back", disabled: !at.step, title: "One step back (←)", on: () => (stop(), back()) }, icon("back"), el("span", {}, "Back")), el("div.slide", {}, line, el("div.marks", {}, marks2)), el("span.of.soft", {}, `${i + 1} / ${all.length}`)),
    el("div.keys", {}, pick, el("button.ghost.key", { "data-key": "play", title: on ? "Pause (space)" : "Play (space)", on: () => (on ? stop() : play()) }, icon(on ? "pause" : "play"), el("span", {}, on ? "Pause" : "Play")),
      el("button.main.key", { "data-key": "next", disabled: at.step === last(), title: "One step on (→)", on: () => (stop(), forth()) }, el("span", {}, "Next"), icon("next"))));
  had && box.querySelector(`[data-key="${had}"]`)?.focus({ preventScroll: true });
}
/** Where other routes leave this one: they share every step before it. */
function leaving() {
  const out = {}, all = scenario().routes, mine = route();
  all.forEach((r, j) => {
    if (r === mine) return;
    const n = r.base === all.indexOf(mine) ? r.leaves : mine.base === j ? mine.leaves : -1;
    if (n >= 0) (out[n + 1] ??= []).push(j);
  });
  return out;
}

// ---- the stage: where you are, the picture, and what is in front of you

function playPage() {
  const s = scenario(), r = route(), start = D.live ? el("button.main", { disabled: !!busy, on: () => ask({ scenario: s.file }) }, icon("play"), "Run it now") : "";
  if (!r) return el("div.empty", {}, icon("play"), el("h1", {}, cap(s.title)), el("p", {}, `Nothing has run yet. This walkthrough has ${many(s.waiting, "test")}. Run ${s.waiting > 1 ? "them" : "it"} with the code in this folder, and watch what happens.`), start, el("p.soft.small", {}, "They run on this computer. After that they run again by themselves when the code changes, until you change branch."));
  if (!r.steps.length) return el("div.empty", {}, icon(r.old ? "again" : r.result === "passed" ? "past" : "breaks"), el("h1", {}, r.title), r.old ? el("p", {}, `This ran with older code. The test ${r.result} ${r.when}, at commit ${r.commit}. Something that it used has changed since, so what it showed may not be true any more.`) : r.result === "passed" ? el("p", {}, "The test passed, and ran none of the project's code. So there is no way to walk here.") : [el("p.bad", {}, `The test ${r.result} before it began.`), el("pre", {}, el("div", {}, r.why))], start);
  lineFor = "";
  return [el("section.scene", { "aria-label": r.title }, el("div.sceneTop", {}, el("div.where", { "aria-live": "polite" }), el("div.tools2")), el("div.alarm"), el("div.picture", {}, picture() === "line" ? el("div.belt") : stage(r)), el("div.front2")), el("div.player", { role: "group", "aria-label": "Player" })];
}
const TOOLS = { routes: ["fork", "What if?", (r, s) => new Set(s.routes.map((q) => q.title)).size - 1], test: ["check", "The test", (r) => r.proof.checks.length], log: ["log", "Log", (r) => r.log.length], follow: ["eye", "Follow a value", (r) => r.follow.length] };
function tools() {
  const r = route(), two = D.layout.walk.pictures;
  return [two.length > 1 ? segment("Picture", two.map((k) => [k, cap(k), { line: "The steps in a row", map: "The same steps on a map of the parts" }[k]]), picture(), (k) => { stop(); at.picture = k; show(); header(); settle(); }) : "",
    Object.entries(TOOLS).map(([k, [sign, says, n]]) => { const count2 = n(r, scenario()); return k === "test" || k === "log" || count2 ? el("button.ghost", { "aria-pressed": String(dock === k), on: () => (dock === k ? shut() : view(k)) }, icon(sign), says, el("span.n", {}, String(count2))) : ""; }),
    el("button.ghost", { "aria-pressed": String(dock === "step"), title: "Everything about this step (d)", on: () => (dock === "step" ? shut() : view("step")) }, icon("list"), "Details")];
}
/** The words above the picture: which step this is and what happens in it. */
function headline(r) {
  const x = r.steps[at.step - 1], st = x && D.stations[x.station], good = r.result === "passed" && !r.differs, group = groupOf(at.step);
  return [el("p.eyebrow", {}, el(`span.chip.${good ? "good" : "bad"}`, { title: `${r.test}, ${r.took} ms` }, icon(good ? "works" : "breaks"), good ? "Test passed" : `Test ${r.result}`),
      D.problems.length ? el("button.chip.refused", { title: "Notes that don't fit the code or the run", on: () => panel(el("h2", {}, "Notes that don't fit the code or the run"), el("ul", {}, D.problems.map((p) => el("li", {}, p)))) }, icon("breaks"), `${many(D.problems.length, "note")} ${D.problems.length > 1 ? "don't" : "doesn't"} fit`) : "",
      group ? el("button.chip.main", { title: "Back out (↑)", on: () => (stop(), go({ step: headOf(at.step).n })) }, icon("up"), `Inside step ${group}, ${D.stations[headOf(at.step).station].name}`) : "",
      el("span", {}, x ? [el("b", {}, st.name), D.areas[st.area] ? ` · ${D.areas[st.area].name}` : "", x.by ? ` · asked by ${D.stations[x.by.station].name}` : ""] : at.step ? "What came out" : cap(scenario().title)), r.when ? el("span.soft", { title: "When this was recorded" }, `Recorded ${r.when}, commit ${r.commit}${r.changed ? " with changes" : ""}`) : ""),
    el("h1", {}, x ? x.says || cap(words(x.fn.split(".").at(-1))) : at.step ? r.ends : r.title)];
}
/** Fills everything that depends on the step you are at. */
function now() {
  const r = route();
  if (at.view !== "play" || !r?.steps.length || !$(".scene")) return;
  fill($(".where"), headline(r)); fill($(".tools2"), tools());
  fill($(".alarm"), r.result !== "passed" || r.differs ? agree(r) : "");
  fill($(".front2"), r.test === scenario().typed && !at.step ? typing() : "", inFront(r), aloud(r));
  document.body.classList.toggle("reading", dock === "step");
  track(); marks();
  dock && !under.length ? docked() : dock && (under = [], docked());
}
const card3 = (sign, says, from, ...inside) => el("section.card3", {}, el("h3", {}, icon(sign), says, from), inside);
/** Three cards: got, did and passed on, or the start and the end in the same places. */
function inFront(r) {
  const x = r.steps[at.step - 1];
  if (x) return el("div.three", {}, card3("ask", "Got", src("run"), gotBox(x)), card3("gear", "Did", src("code", x.file, D.code[x.code].start, x.code), didBox(x, true)), card3(x.raised ? "breaks" : "send", x.raised ? "Failed" : "Passed on", src("run"), gaveBox(x)));
  if (!at.step) return el("div.three", {}, card3("person", "Who asks", src("run"), el("p.big", {}, r.who ? cap(r.who) : "The code never found out"), el("p", {}, r.starts || "Nothing arrived")),
    card3("flag", "What is so before", src("person", r.proof.file, r.proof.setup[0]?.line), r.proof.setup.length ? el("ul", {}, r.proof.setup.map((b) => el("li", {}, b.says))) : el("p.soft", {}, "Nothing is set up first.")), card3("letter", "What is sent", src("run"), parcels(r.steps.find((y) => y.in.contract)?.in)));
  return el("div.three", {}, card3("chat", "Said", src("run"), el("p.big", {}, r.ends), r.answer.raised ? el("p.bad", {}, r.answer.raised.says) : ""),
    card3("eye", "Really there afterwards", src("run"), el("p.big", {}, r.looks.length ? r.looks.map((l) => (l.returned && l.returned !== "nothing" ? `“${l.returned}”` : "Nothing")).join(", ") : "The test didn't look")),
    card3("check", "How we know", src("run"), el("p", {}, el(`b.${r.result === "passed" ? "good" : "bad"}`, {}, r.result === "passed" ? "The test passed" : `The test ${r.result}`), ` in ${r.took} ms, with ${many(r.proof.checks.length, "check")}. `, el("button.more", { on: () => view("test") }, "See them")), r.caught.length ? el("ul", {}, r.caught.map((c) => el("li.bad", {}, c))) : el("p.soft", {}, "Nothing went wrong on the way.")));
}
/** What the program itself wrote down here, and what it kept quiet about. */
function aloud(r) {
  const x = r.steps[at.step - 1], lines = x ? r.log.filter((l) => l.step === x.n) : [];
  if (!r.log.length) return noLog();
  return !x ? "" : el("div.aloud", {}, lines.length ? lines.slice(0, 2).map((l) => entry(l)) : "", x.unlogged ? el("p.gap", {}, icon("breaks"), x.unlogged === "failed" ? "It fails here, and no log line says so." : `It ${x.unlogged} something here, and no log line says so.`) : "", x.gaps.map((g) => el("p.gap", {}, icon("breaks"), `It started another program (${g}). What that did wasn't seen.`)));
}
const parcels = (p) => (p ? [badge(p), el("dl", {}, p.fields.flatMap(([k, v]) => [el("dt", {}, words(k)), el("dd", {}, v)]))] : el("p.soft", {}, "Nothing with a contract."));
const gotBox = (x) => [x.carried ? el("p.big", {}, x.carried) : "", badge(x.in), value(x.got, x.carried ? 2 : 4)];
const gaveBox = (x) => (x.raised ? [el("p.big.bad", {}, x.raised.says), el("p.soft", {}, `${words(x.raised.$type)}, back to ${x.by ? D.stations[x.by.station].name : "the caller"}`)] : nothing(x.gave) ? el("p.soft", {}, "Nothing to tell: it is done.") : [x.returned ? el("p.big", {}, x.returned) : "", badge(x.out), typeof x.gave === "object" ? value(x.gave, 3) : ""]);
function check(c, all, x) {
  return el(`li${c.yes ? ".turned" : ""}`, {}, icon(c.yes ? "turn" : "past"), el("div", {}, c.why || cap(c.says), c.yes ? el("div.turn", {}, c.then ? `Turned here. ${c.then}` : "Turned here.") : "",
    all || c.yes ? el("div.soft.small", {}, `Checked: ${c.says}. `, Object.entries(c.saw).slice(0, 3).map(([k, v]) => `${k} was ${plain(v)}`).join("; "), " ", src("code", x.file, c.line, x.code)) : ""));
}
function didBox(x, short) {
  const all = [x, ...x.inner].flatMap((c) => c.checks.map((k) => [k, c])).sort((a, b) => a[0].order - b[0].order), said = all.filter(([c]) => c.why), told = said.length ? said : all.filter(([c]) => c.yes), asked = x.asked.filter((a) => !["", "nothing"].includes(a.returned));
  const lines = [...told.map(([c, o]) => check(c, false, o)), ...asked.map((a) => el("li", {}, icon("ask"), el("div", {}, `Asked ${D.stations[a.station].name}${a.times > 1 ? ` ${a.times} times` : ""}. `, el("span.soft", {}, a.says || cap(words(a.fn.split(".").at(-1)))), " ", el("b", {}, cut(a.returned, 40)))))], most = short ? 3 : lines.length;
  const list = el("ul.checks", {}, lines.slice(0, most));
  return [x.keeps ? el("p.big", {}, x.raised ? "Tried to save, and failed" : x.state.length ? `${cap(x.keeps)} it` : `Asked to ${x.keeps.slice(0, -1)} it. What changed wasn't seen here`, ...x.state.slice(0, 2).map((q) => el("span.soft", {}, `, ${words(q.name)} ${q.was} → ${q.now}`))) : "", list,
    short && lines.length > most ? el("button.more.small", { on: () => view("step") }, `${lines.length - most} more in the details`) : "", !short && all.length > told.length ? el("button.more.small", { on: (e) => { fill(list, all.map(([c, o]) => check(c, true, o))); e.target.remove(); } }, `All ${all.length} checks, with what they saw`) : "",
    !all.length && !asked.length && !x.keeps ? el("p.soft", {}, "No choices here: it only passes things on.") : ""];
}

// ---- the log: only what the program itself wrote

const entry = (l, here) => el(`button.entry${l.step === here ? ".here" : ""}`, { on: () => l.step && (stop(), go({ step: l.step })) }, el("span.ms", {}, `${l.at.toFixed(1)} ms`), el("span.what", {}, l.what), l.private ? el("span.bad", {}, "holds a private value") : "", el("span.soft.at", {}, l.step ? `step ${route().steps[l.step - 1].no}` : "outside a step"));
const noLog = () => el("p.gap", {}, icon("breaks"), `No log exists: ${D.name} wrote no line on this route. After release, nobody could follow it.`);

// ---- the details at the side. A project chooses their order in .tellback/page.toml.

const FOLD = {
  change: changed,
  contract: (x) => [["Came in", x.in], ["Went out", x.out]].map(([says, p]) => el("div.gapDown", {}, el("h3", {}, says), badge(p), p.contract ? fields(p.held) : el("p.soft", {}, p.type ? "Only parts inside use this. No format is written down for it, so nothing checks it here." : "Nothing with a format of its own."))),
  inside: (x) => (x.inner.length ? x.inner.map((c) => el("div.place", {}, el("p", {}, el("b", {}, c.says || cap(words(c.fn.split(".").at(-1)))), " ", src("code", c.file, D.code[c.code].start, c.code)), value(Object.fromEntries(Object.entries(c.got).filter(([, v]) => !nothing(v))), 2), el("p", {}, el("span.soft", {}, "gave "), c.raised ? el("span.bad", {}, c.raised.says) : value(c.gave, 2)))) : el("p.soft", {}, "It does this in one go, with no inner steps.")),
  rules: (x, st) => [st.never.length ? [el("h3", {}, "It must never", src("person", st.doc, st.lines.never)), el("ul", {}, st.never.map((n) => el("li", {}, n)))] : "", el("h3", {}, "Its rules"), st.rules.length ? st.rules.map((q) => el("p.place", {}, el("b", {}, `${q.id} `), q.says, " ", src("person", q.file, q.line), " ", q.tests ? el("span.good.small", {}, many(q.tests, "test")) : el("span.bad.small", {}, "no test"))) : el("p.soft", {}, "This part has no rules of its own.")],
  wrong: (x, st) => [healthOf(st.id) ? [el("p", {}, el(`b.${colour(healthOf(st.id))}`, {}, count(healthOf(st.id))), " ", el("button.more", { on: () => goHealth(st.id) }, `Everything about ${st.name}`)), el("div", {}, healthOf(st.id).asks.map((a) => askRow(st.id, a)))] : el("p.soft", {}, "Its health isn't measured yet."), st.wrong.length ? [src("person", st.doc, st.lines.wrong), el("table", {}, heads("If", "Then"), st.wrong.map((w) => row(w.if, w.then)))] : el("p.soft", {}, "Nobody wrote down what this part does when something fails.")],
  code: (x) => [el("p.soft.small", {}, `${x.file}, line ${D.code[x.code].start}. The marked lines ran.`), listing(D.code[x.code].text, D.code[x.code].start, new Set(x.ran))],
  time: (x) => el("p", {}, `It began ${x.at} ms into the run and took ${x.took} ms, with the recorder watching.`),
  got: gotBox, did: (x) => didBox(x), gave: gaveBox,
  log: (x) => { const lines = route().log.filter((l) => l.step === x.n); return lines.length ? lines.map((l) => entry(l)) : x.unlogged ? el("p.gap", {}, icon("breaks"), "It does something that matters here, and no log line says so.") : el("p.soft", {}, "It wrote no line in this step."); },
};
const SECTION = { got: ["ask", "What it got"], did: ["gear", "What it did"], gave: ["send", "What it passed on"], log: ["log", "What the log says"], change: ["differs", "What changed"], contract: ["letter", "Contracts"], inside: ["inside", "Inside the code"], rules: ["shield", "Rules"], wrong: ["breaks", "How it copes"], code: ["file", "Code"], time: ["clock", "Timing"] };
const HOW_MANY = { log: (x) => route().log.filter((l) => l.step === x.n).length, inside: (x) => x.inner.length, rules: (x, st) => st.rules.length, contract: (x) => [x.in, x.out].filter((p) => p.contract).length, change: (x) => (x.change.added ? x.change.added.length + x.change.changed.length : 0) };
const folded = {};
function section(k, x, st, i) {
  const n = HOW_MANY[k]?.(x, st), body = el("div.inner"), box = el("details.sec", {}, el("summary", {}, icon(SECTION[k][0]), el("b", {}, SECTION[k][1]), n === undefined ? "" : el("span.count", {}, n ? String(n) : "none")), body);
  const paint2 = () => { if (box.open && !body.firstChild) fill(body, FOLD[k](x, st)); };
  box.open = folded[k] ?? i < D.layout.walk.open; paint2();
  box.addEventListener("toggle", () => { folded[k] = box.open; paint2(); });
  return box;
}
function aboutStep(r) {
  const x = r.steps[at.step - 1];
  if (!x) return [el("h2", {}, at.step ? "The answer" : "The start"), inFront(r), sources(r)];
  const st = D.stations[x.station];
  return [el("div.line", {}, glyph(x.station), el("div.grow", {}, el("p.soft.small", {}, `Step ${x.no}${x.by ? `, asked by ${D.stations[x.by.station].name}` : ""}`), el("h2", {}, st.name)), el("button.ghost", { on: () => part(x.station) }, "About this part")), el("p", {}, x.says, " ", src("person", x.file, D.code[x.code].start, x.code)), D.layout.walk.details.map((k, i) => section(k, x, st, i)), sources(r)];
}
/** Every other way that this can go, as cards. */
function whatIf(r) {
  const s = scenario(), forks = leaving(), at2 = Object.fromEntries(Object.entries(forks).flatMap(([n, list]) => list.map((j) => [j, +n])));
  return [el("h2", {}, "What if?"), el("p.soft", {}, "Every way that a test plays this. Where it shares the first steps, you go on from the same place."), s.routes.map((q, j) => (sameAs(s, q) !== j ? "" : el("button.way2", { "aria-current": q.title === r.title ? "true" : undefined, on: () => { const n = Math.min(at.step, at2[j] ?? 0); stop(); go({ route: j, step: q.steps.length ? n : 0 }); } }, mark(q), el("span", {}, el("b", {}, q.title), el("span.soft.small", {}, q.ends), at2[j] ? el("span.small.warnt2", {}, `Leaves this one at step ${(r.steps[at2[j] - 1] || r.steps.at(-1)).no}`) : "")))),
    el("button.ghost", { on: () => view("ways") }, "Compare all routes and their tests")];
}
function followed(r) {
  if (!r.follow.length) return el("p.soft", {}, "No value travels through three steps or more.");
  const f = r.follow[Math.min(at.value, r.follow.length - 1)], cell = (names) => (names.length ? names.map((n) => words(n) || "value").join(", ") : el("span.soft", {}, "no"));
  return [el("h2", {}, "Follow a value"), el("p.soft", {}, "Pick one. The parts that had it are marked in the picture."), el("div.chips", {}, r.follow.map((g, i) => el("button", { "aria-pressed": String(g === f), on: () => { at.value = i; now(); } }, cut(g.value, 34)))),
    el("table", {}, heads("Step", "Part", "Came in as", "Went out as"), r.steps.map((x) => { const seen2 = f.steps[x.n]; return el("tr", { class: seen2 ? "" : "dim" }, el("td", {}, el("button.more", { on: () => go({ step: x.n }) }, x.no)), el("td", {}, D.stations[x.station].name), el("td", {}, seen2 ? cell(seen2.got) : el("span.soft", {}, "not here")), el("td", {}, seen2 ? cell(seen2.gave) : "")); }))];
}
const DOCK = { step: aboutStep, routes: whatIf, test: (r) => proof(r), ways: () => [el("h2", {}, "All routes"), allWays()], follow: followed, log: (r) => [el("h2", {}, `${D.name}'s log`), el("p.soft", {}, "Only the lines that the program itself wrote."), r.log.length ? el("div.lines", {}, r.log.map((l) => entry(l, at.step))) : noLog()] };
function view(name) {
  stop();
  if ($("aside")) under = [];
  const wide = ["test", "ways"].includes(name);
  dock = name; $("aside") ? docked() : panel(DOCK[name](route()));
  document.body.classList.toggle("wide", wide);
  $("aside .body").scrollTop = 0; $("aside .backKey").hidden = true;
  document.body.classList.toggle("reading", dock === "step");
  fill($(".tools2"), tools()); marks();
}
/** Shows the same details for the step you are at now, and leaves the page where you were reading. */
function docked() {
  const body = $("aside .body"), top = body.scrollTop;
  fill(body, DOCK[dock](route())); body.scrollTop = top;
  $("aside .backKey").hidden = true;
}
/** Marks in the picture the parts that had the value you follow. */
function marks() {
  const f = dock === "follow" && route()?.follow[at.value], had = f ? route().steps.filter((x) => f.steps[x.n]) : [];
  for (const b of document.querySelectorAll(".map .box")) b.classList.toggle("had", had.some((x) => x.station === b.dataset.id));
  for (const m of document.querySelectorAll(".machine")) m.classList.toggle("had", had.some((x) => x.n === +m.dataset.n));
}
const sources = (r) => el("p.soft.small.foot", {}, `This route shows ${r.counts.values.toLocaleString("en")} values from ${r.counts.calls} recorded calls, ${r.counts.functions} functions and ${r.counts.checks} checks read from the code, and ${r.counts.sentences} sentences that stand in the project's code and documents. Press any mark to see its file and line.`);
/** The test itself: what it sets up, does and checks, and which step each check shows. */
function proof(r) {
  const p = r.proof, seen = measured() && H().tests.find((t) => t.id === r.test), show = (n) => el("button.more", { on: () => { stop(); go({ step: n }); } }, n === last() ? "The answer" : `Step ${r.steps[n - 1].no}, ${D.stations[r.steps[n - 1].station].name}`);
  return [el("div.top", {}, el("h2", {}, r.title), el(`b.${r.result === "passed" ? "good" : "bad"}`, {}, cap(r.result)), el("span.soft", {}, `${p.file}, line ${p.line}`), seen ? el("button.more", { on: () => testPanel(seen) }, "Every part it goes through") : ""),
    el("h3", { style: "margin:14px 0 6px" }, "What it checked", src("run")), p.checks.length ? el("table", {}, heads("Line", "Checked", "Expected", "Was", "Shows"), p.checks.map((c) => row(String(c.line), el("code", {}, c.what), c.expected || "true", el("b.good", {}, c.actual), c.steps.length ? c.steps.map(show) : c.answer ? show(last()) : "That nothing was kept"))) : el("p.soft", {}, r.why || "It checked nothing."),
    el("h3", { style: "margin:18px 0 6px" }, "The test", src("code", p.file, p.line)), el("p.soft.small", {}, "Marked: ", el("span.key.act", {}, "what it does"), " ", el("span.key.check", {}, "what it checks")), listing(p.text, p.start, new Set(), p.kinds),
    el("h3", { style: "margin:18px 0 6px" }, "What it sets up first"), p.setup.map((s) => el("details", {}, el("summary", {}, s.says), listing(s.text, s.start, new Set())))];
}
/** Every way this scenario can go, the test that plays it, and what no test here shows. */
function allWays() {
  const s = scenario(), t = s.table, mark = { ran: ["past", "good", "went through"], broke: ["close", "bad", "failed here"] }, bare = t.rules.filter((q) => !q.tests), named = [...new Set(s.routes.map((r) => r.rule).filter(Boolean))], whole = t.parts.filter((p) => !p.routes.includes("broke"));
  return [el("table", {}, heads("", "Route", "Test", "Rule", "Result", "Ends"), s.routes.map((r, i) => row(el(`span.${r.kind}`, { title: D.kinds[r.kind]?.means }, icon(r.kind)), el("span", {}, el("button.more", { on: () => go({ route: i, step: 0 }) }, r.title)), el("span", {}, el("span.small", {}, r.test.split("::")[1]), el("span.soft.small", {}, `, line ${r.line}`)), el("td", { style: "white-space:nowrap" }, r.rule || "none"), el(`b.${r.result === "passed" ? "good" : "bad"}`, {}, `${cap(r.result)}, ${r.took} ms`), r.ends))),
    el("h3", { style: "margin:22px 0 6px" }, "How far each route comes"), el("table.matrix", {}, heads("Part", ...s.routes.map((r) => r.title)), t.parts.map((p) => row(D.stations[p.station].name, ...p.routes.map((w) => (w ? el(`span.${mark[w][1]}`, { title: mark[w][2] }, icon(mark[w][0])) : el("span.soft", { title: "not reached" }, "–")))))),
    el("h3", { style: "margin:22px 0 6px" }, "What these tests don't show"), el("ul", { style: "margin:0;padding-left:18px" },
      el("li", {}, `No test here makes these parts fail: ${whole.map((p) => D.stations[p.station].name).join(", ")}.`),
      el("li", {}, `These tests name ${named.length ? `rule ${named.join(", ")}` : "no rule"}. The parts have ${t.rules.filter((q) => !q.here).length} other rules, and ${bare.length ? `${bare.length} of all have no test anywhere: ` : "each has a test somewhere else."}`, bare.map((q) => el("div.bad", {}, `${q.id}: ${q.says}`)))),
    D.warnings.length ? [el("h3", { style: "margin:22px 0 6px" }, `What the log leaves out (${D.warnings.length})`), el("ul", { style: "margin:0;padding-left:18px" }, D.warnings.map((w) => el("li", {}, w)))] : ""];
}

