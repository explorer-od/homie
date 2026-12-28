// ---- the tests: what each rests on, and which rule it is named after

const NAMED = "Which rule a test belongs to is read from the words in its name. That is what its author claims, not a proof.";
const claimed = () => el("p.note", {}, icon("open"), el("span", {}, NAMED));
const WAYS = {
  all: ["All", () => true], loose: ["Named after no rule", (t) => !t.rule], weak: ["Nothing checked", (t) => t.weak], same: ["Same as another", (t) => t.same], helped: ["Checks only in what it calls", (t) => !t.checks && t.helped], failed: ["Didn't pass", (t) => lastOf(t).some((r) => r.result !== "passed")],
};
let testsAt = { way: "all", part: "", rule: "", text: "" };
const goTests = (change = {}) => { testsAt = { way: "all", part: "", rule: "", text: "", ...change }; $("aside")?.remove(); stop(); go({ view: "tests", part: "" }); show(); scrollTo(0, 0); };
const lastOf = (t) => (H()?.tests || []).filter((x) => x.id.split("[")[0] === t.id);
const partName = (id) => D.stations[id]?.name || id;
function lastRun(t) {
  const runs = lastOf(t), bad = runs.filter((r) => r.result !== "passed").length;
  if (!runs.length) return el("span.soft.small", { title: "Measure the health of the parts to run every test" }, "not run here");
  return el(`span.small.${bad ? "bad" : "good"}`, {}, bad ? `${bad} of ${runs.length} didn't pass` : `passed${runs.length > 1 ? ` with ${runs.length} values` : ""}`);
}
const mentioned = (t) => [...new Set(t.says.match(/\b[A-Z]{2,}-\d+\b/g) || [])];
function testLine(t) {
  const rule = D.catalogue.rules.find((r) => r.id === t.rule), run = lastOf(t)[0], play = D.scenarios.findIndex((s) => s.routes.some((r) => r.test.split("[")[0] === t.id));
  const checks = t.checks + t.helped;
  return el("details.testLine", { "data-id": t.id }, el("summary", {}, el("span", {}, el("b", {}, cap(t.says)), el("span.soft.small", {}, t.id)), el(`span.pill.${t.rule ? "main" : "warn"}`, {}, t.rule || "no rule"), el(`span.pill.${t.weak ? "bad" : "soft"}`, { title: "Read from the code: its own checks, and those in what it calls" }, t.weak ? "nothing checked" : many(checks, "check")), lastRun(t)),
    el("div.inner", {}, rule ? el("p", {}, el("b", {}, `${rule.id} `), rule.says, " ", where(rule.file, rule.line)) : el("p.warnt2", {}, `Its name begins with no rule, so it counts for none.${mentioned(t).length ? ` Its own words mention ${mentioned(t).join(", ")}.` : ""}`),
      t.weak ? el("p.bad", {}, t.weak) : el("p.soft", {}, `${many(t.checks, "check")} of its own${t.helped ? `, ${t.helped} in what it calls` : ""}.`), t.same ? el("p.warnt2", {}, `It does the same as ${t.same}.`) : "",
      el("p.soft.small", {}, `${partName(t.part)}. `, where(t.id.split("::")[0], t.line)), typed(command("test", t.id)),
      el("p", { style: "margin-top:8px" }, play >= 0 ? el("button.ghost", { on: () => go({ view: "play", scenario: play, route: D.scenarios[play].routes.findIndex((r) => r.test.split("[")[0] === t.id), step: 0 }) }, "Walk through it") : "", run ? [" ", el("button.ghost", { on: () => testPanel(run) }, "Where it goes, and its code")] : "")));
}
/** One bar for each part: how many of its rules a test is named after. */
function ruleBars() {
  const parts = Object.entries(Object.groupBy(D.catalogue.rules, (r) => r.part)).map(([id, rules]) => [id, rules, rules.filter((r) => r.tests).length]);
  const [built, later] = [parts.filter(([id]) => D.stations[id]?.built), parts.filter(([id]) => !D.stations[id]?.built)];
  const row = ([id, rules, n]) => el("details.ruleBar", {}, el("summary", {}, el("span", {}, partName(id)), el("span.shares", { role: "img", "aria-label": `${n} of ${rules.length}` }, el("i.merged", { style: `flex:${n}` }), el("i.untasked", { style: `flex:${rules.length - n}` })), el("span.small", {}, `${n} of ${rules.length}`)),
    el("div.inner", {}, rules.map((r) => el("p", {}, el("b", {}, `${r.id} `), r.says, " ", where(r.file, r.line), " ", r.tests ? el("button.more.small", { on: () => goTests({ rule: r.id }) }, many(r.tests, "test")) : el("span.bad.small", {}, "no test is named after it")))));
  return [el("div.card.pad", {}, el("h2", {}, "Rules with a test named after them, in each part"), built.sort((a, b) => a[2] / a[1].length - b[2] / b[1].length).map(row)),
    later.length ? el("details.file", {}, el("summary", {}, el("b", {}, "Parts that aren't built yet"), el("span.n", {}, String(later.length))), el("div", { style: "padding:6px 16px" }, later.map(row))) : ""];
}
function testsPage() {
  const all = D.catalogue.tests, rules = D.catalogue.rules, built = rules.filter((r) => D.stations[r.part]?.built), bare = built.filter((r) => !r.tests);
  const fits = (t) => WAYS[testsAt.way][1](t) && (!testsAt.part || t.part === testsAt.part) && (!testsAt.rule || t.rule === testsAt.rule) && `${t.id} ${t.says} ${t.rule || ""}`.toLowerCase().includes(testsAt.text.toLowerCase());
  const list = el("div"), put = () => { const found = all.filter(fits); fill(list, el("p.soft.small", { role: "status", style: "margin:4px 0" }, many(found.length, "test")), some(found.map(testLine), 40)); };
  const set = (change) => { Object.assign(testsAt, change); show(); }, parts = [...new Set(all.map((t) => t.part))].sort();
  const weak = all.filter((t) => t.weak).length, loose = all.filter((t) => !t.rule).length;
  put();
  return [el("div.head", {}, el("div", {}, el("h1", {}, D.layout.names.tests), el("p.soft", {}, "What each test is there for, what it checks, and how to run it again.")), D.live ? el("button.main", { disabled: !!busy, on: () => ask({ measure: true }) }, measured() ? "Run all tests again" : "Run all tests") : ""), claimed(),
    el("div.tiles", {}, tile("", all.length, "tests in the code", () => goTests()), tile(weak ? "bad" : "good", weak, "check nothing, as far as a program can see", () => goTests({ way: "weak" })), tile(loose ? "warn" : "good", loose, "are named after no rule", () => goTests({ way: "loose" })), tile(bare.length ? "warn" : "good", `${bare.length} of ${built.length}`, "rules of built parts have no test named after them")),
    ruleBars(), el("h2.sect", {}, "Every test"),
    el("div.line.tools", { style: "margin-top:10px" }, el("div.chips", { role: "group", "aria-label": "Show" }, Object.entries(WAYS).map(([k, [says, of]]) => [k, says, all.filter(of).length]).filter(([k, , n]) => k === "all" || n).map(([k, says, n]) => el("button", { "aria-pressed": String(testsAt.way === k), on: () => set({ way: k }) }, says, el("span.n", {}, String(n))))),
      picker(parts, set), testsAt.rule ? el("button.ghost", { on: () => set({ rule: "" }) }, `Rule ${testsAt.rule} ×`) : "", finder(put)), list, yourself(),
    el("details.soft.small", { style: "margin-top:14px" }, el("summary", {}, "What this can't tell"), el("ul", {}, ["A program counts the checks that it recognises: assert, and calls that begin with assert, raises, warns or fail. A check by another name is missed.", "A check can be there and still be the wrong one. The health of the parts breaks the code on purpose to find out.", "The result is the one of the last run of all tests here. It is left out when the code has changed since."].map((x) => el("li", {}, x))))];
}
function picker(parts, set) {
  const box = el("select", { "aria-label": "Part" }, el("option", { value: "" }, "Every part"), parts.map((p) => el("option", { value: p, selected: testsAt.part === p }, partName(p))));
  box.addEventListener("change", () => set({ part: box.value }));
  return box;
}
function finder(put) {
  const box = el("input.filter", { type: "search", placeholder: "Find a test", "aria-label": "Find a test", value: testsAt.text });
  box.addEventListener("input", () => { testsAt.text = box.value; put(); });
  return box;
}
