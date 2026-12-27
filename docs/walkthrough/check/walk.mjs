// Goes through the page as a visitor does: the start, the guided way, the bar at the top, the keys and the search.
import assert from "node:assert/strict";
import { $, click, errors, key, page, run } from "./page.mjs";

const { S, W, get, noOf, TOUR } = page;
page.scenes.home.stage.render = () => {};
const text = (id) => $(id).textContent.replace(/\s+/g, " ").trim();
const button = (box, name) => {
  const found = [...$(box).querySelectorAll("button")].find((b) => b.textContent.includes(name));
  assert(found, `no button “${name}” in ${box}: ${text(box)}`);
  return found;
};

// ---- the start, and one request through all layers
assert(!$("start").hidden, "the page opens with a way in");
click(button("start", "Follow one request"));
const layers = new Set();
for (let stop = 0; stop < TOUR.length; stop++) {
  run(3);
  layers.add(S.layer);
  assert.equal(S.tour, stop);
  assert.equal(text("say"), TOUR[stop].say);
  assert(text("who").includes(`Stop ${stop + 1} of ${TOUR.length}`));
  assert(TOUR[stop].at.step === undefined || page.steps()[S.i].id === TOUR[stop].at.step, `stop ${stop + 1} is lost`);
  const after = $("next").querySelector("small")?.textContent;
  assert(after, `stop ${stop + 1} doesn't say what comes next`);
  click($("next"));
}
assert.equal(layers.size, 3);
assert(!$("start").hidden && /Where would you like to go next/.test(text("start")), "the end tells where to go next");
click(button("start", "See all machines"));
assert.equal(S.view, "plant");

// ---- the bar: where, when, sideways and up
page.open("x:planner");
assert.match(text("crumbs"), /Inside.*3 Understanding.*3\.2 Planner/);
const inner = page.insideOf("x:planner").find((id) => id.startsWith("c:"));
page.open(inner);
page.open(page.insideOf(inner).find((id) => id.startsWith("d:")));
page.open(page.insideOf(page.S.open.at(-1))[0]);
assert($("crumbs").querySelectorAll("li").length <= 6, "a long way is shortened in the middle");
const deep = $("crumbs").querySelectorAll("li").length;
assert(deep >= 5);
click(button("crumbs", "…"));
assert(!$("menu").hidden && $("menu").querySelectorAll("button").length > 0, "the shortened part can be unfolded");
key("Escape");
assert($("menu").hidden);
for (let up = 0; up < 12 && !(S.layer === "real" && !S.open.length); up++) key("u");
assert.equal(S.layer, "real", "one key goes up, level by level, to the house");
page.open("x:planner");
click($("crumbs").querySelectorAll(".more")[2]);
click(button("menu", "Speech port"));
assert.equal(S.open.at(-1), "x:speech", "a level opens what is beside it");
page.ctx.take("good");
page.to(4);
assert(text("crumbs").includes(`“Shampoo is over” Step 5 of ${page.steps().length}`), text("crumbs"));
click($("crumbs").querySelector(".when"));
click($("menu").querySelectorAll("button")[7]);
assert.equal(S.i, 7);

// ---- why this step, in one press
key("w");
assert.match(text("tray"), /Why this step exists.*Without it.*What comes next/);
key("Escape");
assert($("tray").hidden);

// ---- the map and the keys
key("m");
assert(!$("map").hidden && $("map").querySelectorAll(".seen").length > 5, "the map shows what was seen");
key("m");
key("?");
assert(!$("about").hidden && /one level up/.test(text("about")));
key("Escape");

// ---- numbers: never two alike, and a number typed in the search goes there
const parts = Object.values(W.N).filter((n) => n.no);
assert.equal(new Set(parts.map((n) => n.no)).size, parts.length, "two parts have one number");
for (const machine of W.plant.machines) assert.match(noOf(`x:${machine.id}`), /^\d+\.\d+$/);
for (const [typed, id] of [
  ["3.2", "x:planner"],
  ["S1", "S:add"],
  ["t1", Object.keys(W.N).find((k) => k.startsWith("T:"))],
]) {
  key("/");
  $("find").querySelector("input").value = typed;
  $("find").querySelector("input").oninput();
  assert.equal($("find").querySelector("[data-go]").dataset.go, id, typed);
  key("Escape");
}
assert.deepEqual(errors, []);
console.log(`${TOUR.length} stops through ${layers.size} layers, ${parts.length} numbers, none twice`);
process.exit(0);
