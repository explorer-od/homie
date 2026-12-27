// Walks the built page from its opening view by what can really be pressed, opens every sheet and counts what was
// reached. Writes build/coverage.json, and fails if a part can't be reached or a link leads nowhere.
import fs from "node:fs";
import { $, click, errors, page, run, wait } from "./page.mjs";

const { S, W, ctx, get, insideOf, picture, sheetOf } = page;
const NONSENSE = /undefined|NaN|\[object [A-Z]/;
const reached = new Map();
const queue = [];
const dead = [];
const empty = [];
const faults = [];
let sections = 0;
let links = 0;

const add = (id, from) => {
  if (!id || reached.has(id)) return;
  reached.set(id, from);
  queue.push(id);
};
const follow = (element, from) => {
  links++;
  if (get(element.dataset.go)) add(element.dataset.go, from);
  else dead.push([element.dataset.go, from]);
};

// ---- what can be pressed in the pictures
function pictures() {
  const press = (from) =>
    page
      .spots()
      .filter((s) => !s.id.startsWith("q:"))
      .forEach((s) => add(s.id, from));
  page.scenes.home.stage.render = () => {};
  run(1);
  press("real life");
  S.play = false;
  page.layer("touch");
  S.fw = null;
  press("touchpoints");
  for (const point of Object.keys(page.scenes.touch.items)) {
    S.tp = point;
    S.fw = null;
    press("touchpoints");
  }
  page.layer("inside");
  S.wideView = true;
  page.A.zoom = 1;
  for (const picture of ["line", "plant", "loop"]) {
    S.view = picture;
    press(picture);
  }
  S.open = [];
  for (const machine of W.plant.machines) {
    S.who = `x:${machine.id}`;
    S.view = "plant";
    page.sync();
    for (const wire of $("spots").querySelectorAll('[data-go^="e:"]')) add(wire.dataset.go, "who talks to it");
  }
  S.who = null;
  S.view = "line";
  page.sync();
  add("root", "crumbs");
}

// ---- one sheet, with every section opened
async function open(id) {
  const part = get(id);
  if (!part) return dead.push([id, reached.get(id)]);
  for (const inner of picture(id)) add(inner, id);
  const list = sheetOf(id, ctx);
  if (list.length !== 16) faults.push([id, `${list.length} sections`]);
  for (const section of list) {
    sections++;
    if (!section.build) {
      if ((section.why ?? "").length < 5) empty.push([id, section.name]);
      continue;
    }
    const built = section.build();
    const code = part.file?.endsWith(".py");
    if (!code && NONSENSE.test(built.textContent)) faults.push([id, section.name, "says undefined"]);
    for (const element of [built, ...built.querySelectorAll("*")]) {
      if (element.dataset?.go) follow(element, id);
      if (element.run && part.kind === "folder" && section.name === "Spec") {
        element.run();
        await wait(0);
        await wait(0);
        element.querySelectorAll("[data-go]").forEach((inner) => follow(inner, id));
      }
    }
  }
}

function blocks() {
  const count = { all: 0, reached: 0 };
  const walk = (id) => {
    for (const inner of insideOf(id).filter((x) => x.startsWith("b:"))) {
      count.all++;
      if (reached.has(inner)) count.reached++;
      walk(inner);
    }
  };
  Object.keys(W.flow.flow).forEach(walk);
  return count;
}

function checkScenes() {
  const select = () => {
    click($("acts").querySelector("button"));
    return $("tray").querySelectorAll("ul.choose button");
  };
  const count = select().length;
  const seen = new Set();
  for (let i = 0; i < count; i++) {
    click((i ? select() : $("tray").querySelectorAll("ul.choose button"))[i]);
    S.play = false;
    const id = S.sc;
    seen.add(id);
    if (page.noOf(`S:${id}`) !== `S${i + 1}` || !$("who").textContent.includes(`S${i + 1} `))
      faults.push([id, "wrong number"]);
    click($("next"));
    const first = S.t;
    click($("next"));
    click($("back"));
    if (!first || S.t !== first) faults.push([id, "Back skipped a moment"]);
    page.layer("inside");
    page.layer("real");
    if (S.sc !== id) faults.push([id, "lost scenario"]);
  }
  if (seen.size !== 16) faults.push(["house", "expected 16 distinct scenarios"]);
  click(select()[0]);
}

checkScenes();
pictures();
while (queue.length) {
  const id = queue.shift();
  try {
    await open(id);
  } catch (error) {
    faults.push([id, String(error.stack).slice(0, 300)]);
  }
}
const parts = Object.values(W.N).filter((x) => x.kind !== "block");
const left = parts.filter((x) => !reached.has(x.id)).map((x) => x.id);
const kinds = {};
for (const part of parts) {
  const of = (kinds[part.kind] ??= { all: 0, reached: 0 });
  of.all++;
  if (reached.has(part.id)) of.reached++;
}
const small = blocks();
const out = {
  parts: { all: parts.length, reached: parts.length - left.length },
  inner_parts: small,
  by_kind: kinds,
  sheets: reached.size,
  sections,
  links,
  links_that_lead_nowhere: dead,
  sections_without_a_reason: empty,
  faults: [...faults, ...errors],
  not_reached: left,
};
fs.writeFileSync(new URL("../build/coverage.json", import.meta.url), JSON.stringify(out, null, 1));
const bad = dead.length + empty.length + out.faults.length + left.length + small.all - small.reached;
console.log(`${out.parts.reached} of ${out.parts.all} parts, ${small.reached} of ${small.all} inner parts,`);
console.log(`${out.sheets} sheets, ${sections} sections, ${links} links, ${dead.length} lead nowhere, ${bad} problems`);
for (const one of [...dead, ...empty, ...out.faults, ...left].slice(0, 20)) console.log("PROBLEM", JSON.stringify(one));
process.exit(bad ? 1 : 0);
