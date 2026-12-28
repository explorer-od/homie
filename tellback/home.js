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

/** A number with a bar for its share, so that the size can be seen before it is read. */
const gauge = (n, of, says, open, tone = "blue") => el(`${open ? "button" : "div"}.gauge.${of && n === of ? "good" : tone}`, open ? { on: open } : {}, el("strong", {}, String(n), of ? el("span.soft", {}, ` of ${of}`) : ""), el("span.small.soft", {}, says), of ? el("span.meter", { "aria-hidden": "true" }, el("i", { style: `width:${(100 * n) / of}%` })) : "");
/** Every area with its parts. The same picture shows the code as it is, and where a change touches it. */
function areaMap(touched) {
  const parts = Object.values(D.stations).filter((x) => x.job), hot = (id) => touched?.get(id);
  const chip = (p) => { const h = healthOf(p.id), t = hot(p.id); return el(`button.part2${p.built ? "" : ".no"}${t ? ".hot" : ""}`, { title: `${p.built ? "" : "Not built yet. "}${p.job}`, on: () => part(p.id) }, icon(face(p.id).icon), el("span.grow", {}, p.name), t ? el("span.small", {}, t) : !p.built ? el("span.small.soft", {}, "planned") : h ? el("span.meter", { title: count(h), role: "img", "aria-label": count(h) }, el(`i.${colour(h)}`, { style: `width:${(100 * h.proven) / h.of}%` })) : ""); };
  return el("div.areas", {}, Object.entries(D.areas).map(([id, a]) => {
    const mine = parts.filter((p) => p.area === id), shown = touched ? mine.filter((p) => hot(p.id)) : mine, built = mine.filter((p) => p.built).length;
    return !shown.length ? "" : el("section.area", { style: `--tone:${face(id).tone}` }, el("h3", {}, glyph(id), a.name, a.careful ? el("span.small.soft", { title: "A mistake here reaches who may do what, or what is kept" }, "careful") : "", el("span.count", {}, touched ? `${shown.length} of ${mine.length}` : built < mine.length ? `${built} of ${mine.length} built` : String(mine.length))), some(shown.map(chip), 7));
  }));
}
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
  parts: () => (Object.values(D.stations).some((x) => x.job) ? [el("h2.sect", {}, "What the parts are for"), el("p.soft.small", {}, measured() ? "The bar shows how many questions about a part are proven." : "Press a part to see what it does, its rules and its files."), areaMap()] : ""),
  files: () => el("details.file", {}, el("summary", {}, el("b", {}, "Every file"), el("span.n", {}, String((D.inventory || []).length))), repositoryOverview()),
};
function home() {
  const rules = D.catalogue.rules.filter((r) => D.stations[r.part]?.built), all = D.scenarios.flatMap((s) => s.routes), good = all.filter((r) => !r.old && r.result === "passed" && !r.differs).length, tasks = tasksOf(), named = Object.values(D.stations).filter((x) => x.job);
  const parts = Object.entries(H()?.parts || {}).filter(([id]) => !/\.\w+$/.test(id)).map(([, h]) => h), sum = (f) => parts.reduce((n, h) => n + f(h), 0), firstWalk = D.scenarios.findIndex((s) => s.routes[0]?.steps.length), waiting = D.scenarios.reduce((n, s) => n + s.waiting, 0), apart = D.findings.length + D.problems.length;
  const [tone, says] = apart ? ["bad", `${many(apart, "thing")} ${apart > 1 ? "don't" : "doesn't"} agree`] : !all.length ? ["soft", "No walkthrough has run yet"] : waiting || all.some((r) => r.old) ? ["main", "Nothing disagrees in what ran so far"] : ["good", "Nothing disagrees"];
  return [D.live ? "" : el("p.soft.small", {}, D.about),
    el("section.opening", {}, el("div.grow", {}, el(`span.chip.${tone}`, {}, icon(tone === "bad" ? "breaks" : tone === "good" ? "works" : "open"), says), el("h1", {}, D.says || D.name), el("p.soft", {}, `${many(named.length, "part")} in ${many(Object.keys(D.areas).length, "area")}, ${many(D.scenarios.length, "walkthrough")} and ${many(D.tests, "test")}.`)),
      el("div.actions", {}, firstWalk >= 0 ? el("button.main", { on: () => { playAt(firstWalk); play(); } }, icon("play"), "Play a walkthrough") : "", D.review ? el("button.ghost", { on: () => go({ view: "review" }) }, icon("differs"), "See the change") : "", el("button.ghost", { on: () => find2() }, icon("search"), "Find anything"))),
    el("div.gauges", {}, all.length ? gauge(good, all.length, "tests of walkthroughs passed with this code", () => document.getElementById("requests")?.scrollIntoView(), "bad") : gauge("–", 0, "no walkthrough has run yet"),
      rules.length ? gauge(rules.filter((r) => r.tests).length, rules.length, "rules of built parts have a test named after them", () => goTests()) : gauge(D.tests, 0, "tests in the code", () => goTests()), measured() ? gauge(sum((h) => h.proven), sum((h) => h.of), "questions about the parts are proven", () => goHealth(), "warnt") : gauge("–", 0, "the parts were not measured yet", () => goHealth()),
      tasks.length ? gauge(tasks.filter((t) => t.stage === "merged").length, tasks.length, "written tasks have a merge", () => goPlan()) : "", named.length ? gauge(named.filter((p) => p.built).length, named.length, "parts are built, the rest are planned", () => document.getElementById("parts")?.scrollIntoView()) : ""),
    branchCard(), D.layout.home.map((k) => el("div", { id: k }, HOME[k]())), yourself()];
}
/** How a route stands now: a failed or an old run never looks like a good one. */
const mark = (r) => (r.old ? el("span.soft", { title: "Ran with older code" }, icon("again")) : r.result !== "passed" ? el("span.bad", { title: `The test ${r.result}` }, icon("close")) : r.differs ? el("span.bad", { title: r.differs }, icon("differs")) : el(`span.${r.kind}`, { title: D.kinds[r.kind]?.means }, icon(r.kind)));
/** The route of a scenario that needs a look first, or its first one. */
const worst = (s) => s.routes.find((r) => r.old || r.result !== "passed") || s.routes.find((r) => r.differs) || s.routes[0];
/** The first route with the same title: one way can be played with several values. */
const sameAs = (s, r) => s.routes.findIndex((q) => q.title === r.title);
const cap = (x) => x.charAt(0).toUpperCase() + x.slice(1);

function repositoryOverview() {
  const stations = Object.values(D.stations);
  const changed = new Set(D.review?.parts.map(p=>p.id) || []);
  const failed = new Set();
  for (const t of D.review?.evidence?.probe?.cases || []) {
    if (t.status === "failed") {
      for (const part of D.review.parts) {
        if (t.hits.some(([path])=>part.files.includes(path))) failed.add(part.id);
      }
    }
  }
  const areas = new Map(Object.entries(D.areas).map(([id,a])=>[id,{name:a.name,items:[]}]));
  for (const station of stations) {
    if (!areas.has(station.area)) areas.set(station.area,{name:station.area||"Other",items:[]});
    areas.get(station.area).items.push(station);
  }
  const groups = Array.from(areas).filter(([,a])=>a.items.length);
  const files=D.inventory||[];
  const labels={runtime:"Runtime",helper:"Helpers",contract:"Contracts",interface:"Interfaces",fixture:"Test support",migration:"Migrations",tests:"Tests",docs:"Docs",tools:"Tools",generated:"Generated",config:"Config",archive:"Archive",other:"Other"};
  const controls=el("div.roleButtons",{});
  const ledger=el("details",{},el("summary",{},"Inspect file assignments"));
  const box = el("section.card.room.repoTree",{"aria-label":"Repository map"},
    el("div.topx",{},icon("part"),el("h2",{},"Repository map")),
    el("p.soft.small",{},groups.length+" areas · "+stations.length+" components · Select a component for its responsibilities, rules and files."),
    D.review?el("p.small",{},el("b",{style:"color:var(--main)"},"◆ Changed"),"　",el("b.bad",{},"! Failed check reached edits"),"　◇ Planned"):"",
    controls,ledger,el("div.rootx",{style:"margin-top:14px"},D.name),
    el("div.treeGrid",{},groups.map(([id,area])=>el("div.treeArea",{},
      el("div.topx",{},icon(id),el("b",{},area.name)),
      area.items.map(st=>{
        const mark=failed.has(st.id)?"! ":changed.has(st.id)?"◆ ":"";
        return el("button.treePart",{title:st.job||st.id,"data-station":st.id,on:()=>part(st.id),
          "data-state":failed.has(st.id)?"failed":changed.has(st.id)?"changed":"normal"},
          mark,st.built?"":"◇ ",st.name||st.id);
      })))),
    stations.length?"":el("p.soft",{},"No components discovered in this snapshot."));
  if (files.length) {
    const options={all:"All files",...labels};
    const listing=el("div",{style:"max-height:260px;overflow:auto"});
    ledger.append(listing);
    function selectRole(role) {
      const selected=files.filter(f=>role==="all"||f[2]===role);
      const ids=new Set(selected.map(f=>f[1]));
      for(const button of controls.children) button.setAttribute("aria-pressed",String(button.dataset.role===role));
      for(const item of box.querySelectorAll(".treePart")) item.hidden=role!=="all"&&!ids.has(item.dataset.station);
      for(const area of box.querySelectorAll(".treeArea")) area.hidden=!area.querySelector(".treePart:not([hidden])");
      box.querySelector(".rootx").textContent=D.name+" · "+selected.length+" "+options[role].toLowerCase();
      listing.replaceChildren(...selected.map(([path,id,kind,reason])=>el("div.small",{style:"padding:6px;border-bottom:1px solid var(--line)"},
        el("b",{},labels[kind]+" · "),path,el("div.soft",{},D.stations[id]?.name||id," · ",reason))));
    }
    for(const [role,label] of Object.entries(options)){
      const size=role==="all"?files.length:files.filter(f=>f[2]===role).length;
      controls.append(el("button",{"data-role":role,on:()=>selectRole(role)},label+" "+size));
    }
    selectRole("all");
  }
  return box;
}

