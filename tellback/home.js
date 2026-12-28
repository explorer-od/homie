// ---- what to look at first

/** Asked, said, and really there: side by side, and red where they don't agree. */
function agree(r) {
  const wrong = r.differs || r.result !== "passed";
  return el(`div.agree${wrong ? ".wrong" : ""}`, {}, el("div.cells", {}, el("div", {}, el("h3", {}, "Asked"), el("p", {}, r.starts || "Nothing arrived")), el("div", {}, el("h3", {}, "Said"), el("p", {}, r.ends)),
    el("div", {}, el("h3", {}, "Really there afterwards"), el("p", {}, r.looks.length ? r.looks.map((x) => (x.returned && x.returned !== "nothing" ? `“${x.returned}”` : "Nothing")).join(", ") : "The test didn't look"))),
    wrong ? el("p.verdict", {}, icon("breaks"), " ", r.result !== "passed" ? `The test ${r.result}. ${r.why}` : r.differs) : "");
}
function first() {
  const all = D.scenarios.flatMap((s) => s.routes), old = all.filter((r) => r.old).length, passed = all.filter((r) => !r.old && r.result === "passed").length, waiting = D.scenarios.reduce((n, s) => n + s.waiting, 0);
  const says = [`${passed} of ${all.length} tests passed`, old ? `${old} ran with older code, so they don't count` : "", waiting ? `${waiting} haven't run yet` : ""].filter(Boolean).join(", ");
  if (!all.length) return "";
  const apart = D.findings.length + D.problems.length;
  return el("div", {}, apart ? el("h2.sect", {}, "What doesn't agree") : "", el("p.soft", {}, `${says}. In ${all.filter((r) => r.looks?.length).length} of them, the test also looked at what is really there afterwards.`),
    D.findings.map((f) => { const s = D.scenarios[f.scenario], r = s.routes[f.route]; return el("div.card.room", {}, el("h3", {}, `${s.title}: ${r.title.charAt(0).toLowerCase() + r.title.slice(1)}`), r.steps.length ? agree(r) : el("p.bad", {}, f.says), el("button.more", { on: () => go({ view: "play", scenario: f.scenario, route: f.route, step: 0 }) }, "Walk through it")); }),
    D.problems.length ? el("div.card.room", {}, el("h3", {}, "Notes that don't fit the code or the run"), el("ul", { style: "margin:6px 0 0;padding-left:18px" }, D.problems.map((p) => el("li", {}, p)))) : "");
}

/** A box for your own words. A real test sends them through the project's real code. */
function typing() {
  const s = D.scenarios.find((x) => x.typed);
  if (!s) return "";
  const send = (e) => { e.preventDefault(); const said = e.target.elements.said.value.trim(); if (said) ask({ test: s.typed, say: said }); };
  const form = el("form.card.say", {}, el("label", { for: "said" }, icon("person"), " Say something yourself"),
    el("input", { id: "said", name: "said", maxlength: 200, autocomplete: "off", disabled: !D.live || !!busy, placeholder: D.live ? s.routes[0]?.starts || "" : "Works in the live page on your own computer" }), D.live ? el("button.main", { type: "submit", disabled: !!busy }, "Send it") : "",
    el("p.soft.small", {}, `A test sends your words through ${D.name}'s real code.`));
  form.addEventListener("submit", send);
  return form;
}

// ---- the first page: where the project stands, and a door to everything else

const walkCard = (s, i) => {
  const ways2 = s.routes.filter((r, j) => sameAs(s, r) === j), r = ways2[0];
  return el("section.walkCard", {}, el("h3", {}, cap(s.title)), r ? el("p.soft", {}, r.starts || r.title, " → ", r.ends) : el("p.soft", {}, `${many(s.waiting, "test")} waiting to be played`),
    ways2.length ? el("div.ways3", {}, ways2.map((q) => el("button.wayDot", { title: `${q.title}: ${q.ends}`, on: () => playAt(i, s.routes.indexOf(q)) }, mark(q), el("span", {}, q.title)))) : "",
    el("div.actions", {}, r ? el("button.main", { on: () => { playAt(i); play(); } }, icon("play"), "Play it") : el("button.ghost", { on: () => playAt(i) }, "Open"), r?.steps.length ? el("span.soft.small", {}, many(r.steps.filter((x) => !x.depth).length, "main step")) : ""));
};
/** What the first page can show. A project chooses the order in .tellback/page.toml. */
const HOME = {
  agree: () => first(),
  plan: () => planCard(),
  stands: () => stands(),
  requests: () => (D.scenarios.length ? [el("h2.sect", {}, "Follow one request"), typing(), el("div.walkCards", {}, [...D.scenarios.entries()].sort(([, a], [, b]) => !a.routes.length - !b.routes.length).map(([i, s]) => walkCard(s, i)))] : ""),
  parts: () => wholePicture(),
  files: () => ledger(),
};
function home() {
  const all = D.scenarios.flatMap((s) => s.routes), shownParts = Object.keys(D.stations).length, firstWalk = D.scenarios.findIndex((s) => s.routes[0]?.steps.length), waiting = D.scenarios.reduce((n, s) => n + s.waiting, 0), apart = D.findings.length + D.problems.length;
  const [tone, says] = apart ? ["bad", `${many(apart, "thing")} ${apart > 1 ? "don't" : "doesn't"} agree`] : !all.length ? ["soft", "No walkthrough has run yet"] : waiting || all.some((r) => r.old) ? ["main", "Nothing disagrees in what ran so far"] : ["good", "Nothing disagrees"];
  return [D.live ? "" : el("p.soft.small", {}, D.about),
    el("section.opening", {}, el("div.grow", {}, el("h1", {}, D.says || D.name), el("p.soft", {}, `${many((D.inventory || []).length, "file")}, ${many(shownParts, "part")}, ${many(graph().uses.length, "connection")}, ${many(D.tests, "test")}. `, el("button.verdict2", { "data-tone": tone, on: () => document.getElementById("agree")?.scrollIntoView() }, icon(tone === "bad" ? "breaks" : tone === "good" ? "works" : "open"), says))),
      el("div.actions", {}, D.review ? el("button.main", { on: () => go({ view: "review" }) }, icon("differs"), "See the change") : "", firstWalk >= 0 ? el(`button.${D.review ? "ghost" : "main"}`, { on: () => { playAt(firstWalk); play(); } }, icon("play"), "Play a walkthrough") : "")),
    D.layout.home.map((k) => el("div", { id: k }, HOME[k]())), branchCard(), yourself()];
}
/** How a route stands now: a failed or an old run never looks like a good one. */
const mark = (r) => (r.old ? el("span.soft", { title: "Ran with older code" }, icon("again")) : r.result !== "passed" ? el("span.bad", { title: `The test ${r.result}` }, icon("close")) : r.differs ? el("span.bad", { title: r.differs }, icon("differs")) : el(`span.${r.kind}`, { title: D.kinds[r.kind]?.means }, icon(r.kind)));
/** The route of a scenario that needs a look first, or its first one. */
const worst = (s) => s.routes.find((r) => r.old || r.result !== "passed") || s.routes.find((r) => r.differs) || s.routes[0];
/** The first route with the same title: one way can be played with several values. */
const sameAs = (s, r) => s.routes.findIndex((q) => q.title === r.title);
const cap = (x) => x.charAt(0).toUpperCase() + x.slice(1);
