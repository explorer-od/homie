// ---- the plan: what was asked for, and what git shows was built

const STAGE = {
  merged: ["good", "Merged", "git shows a merge for every task of it"],
  building: ["main", "In progress", "Some of its tasks are merged or have a branch"],
  branch: ["main", "On a branch", "A branch with this name isn't merged"],
  waiting: ["soft", "Not started", "git shows no branch and no merge with this name"],
  untasked: ["warn", "Approved, no tasks", "Somebody said yes, and no task is written down"],
  unplanned: ["warn", "No task names it", "It was asked for, and no task says that it does it"],
  draft: ["soft", "Not approved", "Nobody said yes to it yet"],
  unknown: ["soft", "Not known", "git here doesn't know the main branch, so nothing can be said"],
};
const planned = () => D.plans?.plans || [];
const stagePill = (s, says) => el(`span.pill.${STAGE[s][0]}`, { title: STAGE[s][2] }, says || STAGE[s][1]);
/** A plan whose tasks are all merged can still ask for something that no task names. */
function planPill(p) {
  const none = p.wants.filter((w) => !w.tasks.length).length;
  return p.stage === "merged" && none ? el("span.pill.warn", { title: `Every written task is merged, and ${none} things asked for are named by no task` }, `Merged, ${none} unnamed`) : stagePill(p.stage);
}
const tally = (list, of) => list.reduce((n, x) => ((n[of(x)] = (n[of(x)] || 0) + 1), n), {});
const goPlan = (id = "") => { $("aside")?.remove(); stop(); go({ view: "plan", part: id }); };
/** A bar with one piece for each kind, as wide as its share. The words beside it say the same. */
function shares(counts, label) {
  const all = Object.entries(counts).filter(([, n]) => n);
  return el("span.shares", { role: "img", "aria-label": `${label}: ${all.map(([k, n]) => `${n} ${STAGE[k][1].toLowerCase()}`).join(", ") || "none"}` }, all.map(([k, n]) => el(`i.${k}`, { style: `flex:${n}`, title: `${n} ${STAGE[k][1].toLowerCase()}` })));
}
const legend = (keys) => el("div.keys.small.soft", {}, keys.map((k) => el("span", { title: STAGE[k][2] }, el(`i.${k}`), STAGE[k][1])));
const tile = (kind, big, says, open) => el(`${open ? "button" : "div"}.tile${kind ? `.${kind}` : ""}`, open ? { on: open } : {}, el("strong", {}, String(big)), el("span.soft.small", {}, says));
const tasksOf = () => planned().flatMap((p) => p.tasks.map((t) => ({ ...t, plan: p })));
/** Everything that the plan leaves open or that its records say otherwise than git. */
function planGaps() {
  return [
    ["Records that git doesn't agree with", tasksOf().filter((t) => t.apart).map((t) => [t.plan, `${t.id} · ${t.title}`, t.apart])],
    ["Approved, and no task is written down", planned().filter((p) => p.stage === "untasked").map((p) => [p, p.title, p.unlisted.length ? `Work was merged or begun for ${p.unlisted.map((u) => u.task).join(", ")}, which no list names` : `${many(p.wants.length, "thing")} asked for`])],
    ["Asked for, and no task names it", planned().filter((p) => !["untasked", "draft"].includes(p.stage)).flatMap((p) => p.wants.filter((w) => w.stage === "unplanned").map((w) => [p, `${w.id}`, w.says]))],
    ["Work that no task list names", planned().filter((p) => p.stage !== "untasked").flatMap((p) => p.unlisted.map((u) => [p, u.task, u.merged.length ? `Merged in ${u.merged.map((m) => `#${m.number}`).join(", ")}` : `On the branch ${u.branches[0]}`]))],
    ["Waiting for an answer or stuck", tasksOf().flatMap((t) => t.open.map(([k, v]) => [t.plan, `${t.id} · ${t.title}`, `${k}: ${v}`]))],
    ["Tasks that name a rule nobody wrote down", tasksOf().filter((t) => t.unwritten.length).map((t) => [t.plan, `${t.id} · ${t.title}`, t.unwritten.join(", ")])],
  ].filter(([, list]) => list.length);
}
const gapList = () => planGaps().map(([says, list]) => el("details.file", {}, el("summary", {}, el("b", {}, says), el("span.n", {}, String(list.length))),
  el("div", { style: "padding:4px 16px 10px" }, some(list.map(([p, name, why]) => el("button.openLine", { on: () => goPlan(p.id) }, el("span.soft.small", {}, p.id), el("b", {}, cut(name, 90)), el("span.soft", {}, cut(why, 200)))), 12))));
const where = (file, line) => el("button.src.person", { title: "Press to copy where it stands", on: () => copy(line ? `${file}:${line}` : file) }, line ? `line ${line}` : file);
const testsOfRule = (id) => (D.catalogue?.tests || []).filter((t) => t.rule === id);
const ruleChip = (id) => { const n = testsOfRule(id).length; return el("button.peer", { title: "Tests that are named after this rule", on: () => goTests({ rule: id }) }, `${id} `, el(`span.small.${n ? "soft" : "bad"}`, {}, n ? many(n, "test") : "no test")); };
const taskChip = (p, id) => { const t = p.tasks.find((x) => x.id === id); return el("button.peer", { title: `${t.title}. ${STAGE[t.stage][1]}`, on: () => { const row = document.getElementById(`${p.id}-${id}`); row.closest("details").open = true; row.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" }); } }, el(`i.spot.${t.stage}`), id); };

function planTasks(p) {
  return el("details.file", { open: true }, el("summary", {}, el("b", {}, "Tasks"), el("span.n", {}, String(p.tasks.length))), el("div.planRows", {},
    p.tasks.map((t) => el("div.planRow", { id: `${p.id}-${t.id}` }, el("b", {}, t.id), el("div", {}, el("p", {}, t.title, " ", stagePill(t.stage), " ", where(p.work, t.line)),
      t.apart ? el("p.warnt2.small", {}, icon("differs"), ` ${t.apart}`) : t.state ? el("p.soft.small", {}, `Its record says “${t.state}”`) : "",
      t.merged.length || t.branches.length ? el("p.soft.small", {}, [t.merged.length ? `Merged: ${t.merged.map((m) => `${m.number ? `#${m.number} ` : ""}on ${m.when} (${m.commit})`).join(", ")}` : "", t.branches.length ? `Not merged: ${t.branches.join(", ")}` : ""].filter(Boolean).join(". ")) : "",
      t.open.map(([k, v]) => el("p.bad.small", {}, `${k}: ${v}`)), t.rules.length || t.unwritten.length ? el("p", {}, t.rules.map(ruleChip), t.unwritten.map((r) => el("span.peer.bad", { title: "No part's document has a rule with this name" }, `${r} isn't written down`))) : ""))),
    p.unlisted.map((u) => el("div.planRow", {}, el("b", {}, u.task), el("div", {}, el("p", {}, "No task list names this work ", stagePill(u.merged.length ? "merged" : "branch")), el("p.soft.small", {}, u.merged.length ? u.merged.map((m) => `#${m.number} on ${m.when} (${m.commit})`).join(", ") : u.branches.join(", "))))),
    p.tasks.length || p.unlisted.length ? "" : el("p.soft", { style: "padding:8px 0" }, "None are written down, and git shows no work for it.")));
}
function planOne(p) {
  return [el("div.head", {}, el("div", {}, el("button.more", { on: () => goPlan() }, "‹ All plans"), el("h1", {}, `${p.id} · ${p.title}`), el("p.soft", {}, `Its file says “${p.status || "nothing about a yes"}”. `, where(p.file))), planPill(p)),
    el("div.card.pad", {}, shares(tally(p.tasks, (t) => t.stage), "Tasks"), el("p.soft.small", { style: "margin-top:8px" }, planSays(p))),
    el("details.file", { open: true }, el("summary", {}, el("b", {}, "What must be true afterwards"), el("span.n", {}, String(p.wants.length))), el("div.planRows", {},
      p.wants.map((w) => el("div.planRow", {}, el("b", {}, w.id), el("div", {}, el("p", {}, w.says.replaceAll("**", "").replace(/\[([^\]]*)\]\([^)]*\)/g, "$1"), " ", where(p.file, w.line)), el("p", {}, stagePill(w.stage), " ", w.tasks.map((t) => taskChip(p, t)))))))),
    planTasks(p), planLimits()];
}
function planSays(p) {
  const n = tally(p.tasks, (t) => t.stage), none = p.wants.filter((w) => !w.tasks.length).length;
  if (!p.tasks.length) return `${many(p.wants.length, "thing")} asked for, no tasks written down${p.unlisted.length ? `. git shows work for ${p.unlisted.map((u) => u.task).join(", ")}` : ""}`;
  return `${n.merged || 0} of ${many(p.tasks.length, "task")} merged${n.branch ? `, ${n.branch} on a branch` : ""}${none ? `. ${none} of ${p.wants.length} things asked for are named by no task` : ""}`;
}
const planLimits = () => el("details.soft.small", { style: "margin-top:14px" }, el("summary", {}, "What this can't tell"), el("ul", {}, [
  D.plans.main.name ? `git knows ${D.plans.main.name} as it was last fetched: ${D.plans.main.commit}, ${D.plans.main.when}. Fetch again to see newer merges.` : "git here doesn't know the main branch, so nothing is said about what was built.",
  "“Merged” means that a change with this task's name went into the main branch. It doesn't prove that what was asked for is true. The tests and the health of the parts are about that.",
  "Work is found by the names of branches and merges. Work under another name is missed.", "A plan may leave out why. Its file has the last word."].map((x) => el("li", {}, x))));
let planFilter = "";
function planPage() {
  const one = planned().find((p) => p.id === at.part);
  if (one) return planOne(one);
  const all = planned();
  if (!all.length) return [el("h1", {}, D.layout.names.plan), el("p", { style: "margin:8px 0" }, "This project doesn't say where it writes its plans down, so there is nothing to show. Name the files as asks in .tellback/plans.toml.")];
  const tasks = tasksOf(), stages = tally(all, (p) => p.stage), wants = all.flatMap((p) => p.wants), bad = tasks.filter((t) => t.apart).length, loose = wants.filter((w) => w.stage === "unplanned").length;
  const shown = all.filter((p) => !planFilter || p.stage === planFilter);
  return [el("div.head", {}, el("div", {}, el("h1", {}, D.layout.names.plan), el("p.soft", {}, `What was asked for in ${many(all.length, "plan")}, and what git shows was built${D.plans.main.name ? `, up to ${D.plans.main.name} at ${D.plans.main.commit} of ${D.plans.main.when}` : ""}.`))),
    el("div.tiles", {}, tile("", all.length, "plans"), tile("good", `${tasks.filter((t) => t.stage === "merged").length} of ${tasks.length}`, "written tasks have a merge"), tile(stages.untasked ? "warn" : "", stages.untasked || 0, "approved, with no tasks", () => { planFilter = "untasked"; show(); }), tile(loose ? "warn" : "", `${loose} of ${wants.length}`, "things asked for that no task names"), tile(bad ? "warn" : "good", bad, "records that git doesn't agree with")),
    el("div.chips.tools", { role: "group", "aria-label": "Show" }, [["", "All", all.length], ...Object.keys(STAGE).filter((s) => stages[s]).map((s) => [s, STAGE[s][1], stages[s]])].map(([s, says, n]) => el("button", { "aria-pressed": String(planFilter === s), on: () => { planFilter = s; show(); } }, says, el("span.n", {}, String(n))))),
    el("div.card.planList", {}, shown.map((p) => el("button.planLine", { on: () => goPlan(p.id) }, el("b.soft", {}, p.id), el("span", {}, el("b", {}, p.title), el("span.soft.small", {}, planSays(p))), shares(p.tasks.length ? tally(p.tasks, (t) => t.stage) : { [p.stage]: 1 }, p.title), planPill(p)))),
    legend(["merged", "branch", "waiting", "untasked", "draft"]), planGaps().length ? [el("h2.sect", {}, "What doesn't fit yet"), el("div", { style: "margin-top:10px" }, gapList())] : "", planLimits()];
}
/** The plan in a few lines, for the first page. */
function planCard() {
  if (!planned().length) return "";
  const gaps = planGaps();
  return [el("h2.sect", {}, D.layout.names.plan), el("div.card.pad", { style: "margin-top:10px" }, planned().map((p) => el("button.planLine.slim", { on: () => goPlan(p.id) }, el("b.soft", {}, p.id), el("span", {}, cut(p.title, 70)), shares(p.tasks.length ? tally(p.tasks, (t) => t.stage) : { [p.stage]: 1 }, p.title), planPill(p))),
    legend(["merged", "branch", "waiting", "untasked", "draft"]), gaps.length ? el("p", { style: "margin-top:10px" }, el("button.more", { on: () => goPlan() }, `${gaps.reduce((n, [, l]) => n + l.length, 0)} things don't fit yet: ${gaps.map(([s, l]) => `${l.length} ${s.charAt(0).toLowerCase()}${s.slice(1)}`).join(", ")}`)) : "")];
}

// ---- see for yourself: the exact state, and what to type to get it again

const command = (what, test) => (D.layout?.commands[what] || "").replace("{test}", () => (test ? `'${test.replaceAll("'", "'\\''")}'` : ""));
const typed = (text) => el("div.typed", {}, el("code", {}, text), el("button.ghost", { on: () => copy(text, "Command copied") }, "Copy"));
function yourself(...more) {
  const s = D.source, all = [...more, ["Every scenario", command("all")], ["The health of the parts", command("health")]].filter(([, c]) => c);
  return s ? el("details.file", { style: "margin-top:18px" }, el("summary", {}, el("b", {}, "See for yourself"), el("span.soft.small", {}, `${s.branch === "HEAD" ? "" : `${s.branch}, `}commit ${s.commit}${s.changed ? ", with changes that aren't committed" : ""}`)),
    el("div", { style: "padding:10px 16px" }, el("p.soft.small", {}, `Read ${s.when} with Python ${s.python}. Type these in the project's folder at this commit to get the same.`), all.map(([says, c]) => [el("h3.small", {}, says), typed(c)]))) : "";
}
