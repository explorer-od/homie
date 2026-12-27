// What stands behind a sentence: where it comes from, the tests that check it, and what they said about these files.
import { h, p } from "../dom.js";
import { CLAIMS } from "../data.js";
import { get } from "../atlas/nodes.js";
import { list, many } from "./bits.js";

const { claims, states, results } = CLAIMS;
export const TONE = {
  verified: "ok",
  read: "new",
  fault: "bad",
  failing: "bad",
  unproved: "part",
  planned: "plan",
  open: "plan",
  ours: "plan",
};
export const RESULTS = {
  fresh: () => `The tests ran on exactly these files: ${results.where}, ${results.when.replace("T", " ").slice(0, 16)} UTC.`,
  stale: () => `The last test run, of ${results.when.slice(0, 10)}, was on other files. Run docs/walkthrough/check/docker again.`,
  missing: () => "The tests haven't run on these files here. Run docs/walkthrough/check/docker, then open the page again.",
}[results.state];

export const claim = (key) => claims[key];
export const proofTag = (key) => h(`span.tag.${TONE[claims[key].state]}`, states[claims[key].state]);
export const outcome = (test) => results.tests[test] ?? { fresh: "no result", stale: "not run on these files", missing: "not run yet" }[results.state];

function tests(names, title) {
  if (!names?.length) return "";
  const row = (name) => {
    const [file, at] = name.split("::");
    return h("li", h("code", at), ` ${outcome(name)}`, h("small", ` ${file}`));
  };
  return h(
    "details",
    h("summary", `${title}: ${many(names.length, "test")}`),
    h("ul.plain", ...names.slice(0, 40).map(row)),
    names.length > 40 ? p(`${names.length - 40} more`) : "",
  );
}

// One sentence with its proof. `says` is what the page shows, where that differs from the register.
export function proved(key, go, says) {
  const one = claims[key];
  const from = one.by.map((id) => (id.startsWith("run:") ? `the recorded run ${id.slice(4)}` : go(id, get(id)?.name)));
  return h(
    "li",
    { "data-claim": key },
    proofTag(key),
    ` ${says ?? one.says}`,
    from.length ? h("small", " From ", ...from.flatMap((x, i) => (i ? [", ", x] : [x])), ".") : "",
    one.old ? h("p.warn", "Homie's code has changed here since this was written.") : "",
    tests(one.tests, "Checked by"),
    tests(one.ran, "No test checks this sentence. These run the code"),
  );
}

// Which sentences are about one part.
const PREFIX = { machine: "machine", dept: "department", function: "function", gap: "gap", scenario: "scene", touch: "point", firmware: "patch", flow: "flow", loop: "end" };
export function claimsAbout(n) {
  const name = n.id.slice(2);
  const own = n.kind === "firmware" ? n.f.id : n.kind === "function" ? name : n.kind === "loop" ? "" : name;
  const start = `${PREFIX[n.kind]}:${own}`;
  return PREFIX[n.kind]
    ? Object.keys(claims).filter((key) => key === start || key.startsWith(own ? `${start}.` : start))
    : [];
}

// The rules a part must keep and the tests that name it, with their results.
export function testsPart(n, rules, others, go) {
  const about = claimsAbout(n);
  const rule = (id) => {
    const r = get(id);
    const names = (r.tests ?? []).map((t) => `${get(t).file}::${get(t).name}`);
    const said = names.map(outcome);
    const passed = said.filter((x) => x === "passed").length;
    return h(
      "li",
      go(id),
      " ",
      r.says,
      h("small", names.length ? ` ${many(names.length, "test")}, ${passed} passed on these files.` : " No test is named after this rule."),
    );
  };
  return h(
    "div",
    p(RESULTS()),
    about.length ? h("div", h("h4", "What this page says about it"), h("ul.plain", ...about.map((key) => proved(key, go)))) : "",
    rules.length ? h("div", h("h4", "Rules it must keep"), h("ul.plain", ...rules.map(rule))) : "",
    others.length ? h("div", h("h4", "Tests that use it"), list(go, others)) : "",
  );
}
