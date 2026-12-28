// ---- one search over everything, and the keys

/** Everything that can be opened by its name. */
function everything() {
  const out = [];
  const add = (kind, name, hint, open) => out.push({ kind, name, hint, open, text: `${kind} ${name} ${hint}`.toLowerCase() });
  if (D.review?.walks) {
    for (const [k, [says]] of Object.entries(TABS)) add("go", `This change: ${says}`, "", () => openTab(k));
    for (const w of walksOf()) add("walk", w.title, `${w.scenario} · ${WALK[w.status][1]}`, () => openWalk(w.test));
    for (const r of D.review.rules) add("rule", r.key, `${r.is} · ${r.now || r.was}`, () => follow({ view: "rules", id: `${r.component}/${r.key}` }));
    for (const f of D.review.files) add("file", f.file, "changed", () => follow({ view: "code", id: f.file }));
  } else D.scenarios.forEach((s, i) => s.routes.forEach((r, j) => add("walk", r.title, s.title, () => go({ view: "play", scenario: i, route: j, step: 0 }))));
  add("go", D.layout.names.home, "where the project stands", () => go({ view: "home" }));
  add("go", D.layout.names.health, "", () => goHealth());
  add("go", D.layout.names.tests, "", () => goTests());
  add("go", D.layout.names.kit, "colours, drawings and settings", () => PLACES.kit[1]());
  for (const p of planned()) {
    add("plan", `${p.id} ${p.title}`, STAGE[p.stage][1], () => goPlan(p.id));
    for (const t of p.tasks) add("task", `${p.id}/${t.id} ${t.title}`, STAGE[t.stage][1], () => goPlan(p.id));
  }
  for (const t of D.catalogue.tests) add("test", cap(t.says), t.id, () => goTests({ text: t.id }));
  for (const p of Object.values(D.stations).filter((x) => x.job)) {
    add("part", p.name, p.job, () => part(p.id));
    for (const q of p.rules) add("rule", q.id, q.says, () => part(p.id));
  }
  return out;
}
/** The best matches first: every word must be in it, and a match in the name counts more. */
function matches(all, typed) {
  const wanted = typed.toLowerCase().split(/\s+/).filter(Boolean);
  const score = (x) => wanted.reduce((n, w) => n + (x.name.toLowerCase().startsWith(w) ? 3 : x.name.toLowerCase().includes(w) ? 2 : 1), 0);
  return all.filter((x) => wanted.every((w) => x.text.includes(w))).sort((a, b) => (wanted.length ? score(b) - score(a) : 0)).slice(0, 12);
}
function find2(start = "") {
  $(".finder")?.remove();
  const all = everything(), input = el("input", { type: "text", placeholder: "Find a walkthrough, plan, test, rule or part", "aria-label": "Find anything", autocomplete: "off" }), list = el("div.found", { role: "listbox" });
  let found = [], at2 = 0;
  const shut = () => $(".finder")?.remove();
  const pick = (x) => { shut(); x && (stop(), x.open()); };
  const paint = () => fill(list, found.length ? found.map((x, i) => el("button.hit", { role: "option", "aria-selected": String(i === at2), on: () => pick(x) }, el("span.kind", {}, x.kind), el("b", {}, x.name), el("span.soft.small", {}, cut(x.hint, 80)))) : el("p.soft.small.padx", {}, "Nothing by that name."));
  const search = () => { found = matches(all, input.value); at2 = 0; paint(); };
  input.value = start;
  input.addEventListener("input", search);
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); at2 = (at2 + (e.key === "ArrowDown" ? 1 : -1) + found.length) % (found.length || 1); paint(); }
    if (e.key === "Enter") { e.preventDefault(); pick(found[at2]); }
    if (e.key === "Escape") shut();
  });
  const sheet = el("div.finder", { role: "dialog", "aria-label": "Find" }, el("div.sheet", {}, input, list, el("p.soft.small.padx", {}, "↑ ↓ to move · Enter to open · ? for all keys")));
  sheet.addEventListener("click", (e) => e.target === sheet && shut());
  document.body.append(sheet);
  search();
  input.focus();
}
const KEYS = [["⌘K or /", "Find anything"], ["1 to 5", "On a change: overview, walkthroughs, code, rules, tests"], ["j and k", "Next and previous walkthrough"], ["n and p", "Next and previous difference"], ["space", "Play or pause"], ["← →", "One step back or on"], ["↓ ↑", "Look inside a step, and back out"], ["d", "The details of a step"], ["?", "These keys"], ["Esc", "Close"]];
const keys = () => panel(el("h2", {}, "Keys"), el("dl", {}, KEYS.flatMap(([k, says]) => [el("dt", {}, el("kbd", {}, k)), el("dd", {}, says)])));

addEventListener("keydown", (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); return find2(); }
  if (e.target.matches("input, select, textarea") || e.metaKey || e.ctrlKey || e.altKey || $(".finder")) return;
  if (e.key === "/") { e.preventDefault(); return find2(); }
  if (e.key === "?") return keys();
  if (at.view !== "review" || !D.review?.walks) return;
  const to = Object.keys(TABS)[+e.key - 1];
  if (to) return openTab(to);
  if (e.key === "j" || e.key === "k") { tab = "walks"; return nextWalk(e.key === "j" ? 1 : -1); }
  if (tab !== "walks") return;
  if (e.key === "n" || e.key === "p") { stopDiff(); nextDiff(e.key === "n" ? 1 : -1); }
  if (e.key === " " && !e.target.matches("button, summary")) { e.preventDefault(); playDiff(); }
});
