// ---- the line: every step is a machine, and what it gets travels on the belt

/** One machine. The walkthrough and the review both stand on such machines, so code and change look alike. */
function machine(m) {
  return el(`div.machine${m.state ? `.${m.state}` : ""}`, { "data-id": m.id, "data-n": m.n, style: `--tone:${m.tone}` },
    el("button.front", { "aria-label": [m.no, m.name, m.says, m.said].filter(Boolean).join(". "), on: m.on }, el("span.top", {}, el("span.glyph", { "aria-hidden": "true" }, icon(m.icon)), el("span.who", {}, m.no ? el("b.no", {}, m.no) : "", el("b", {}, m.name), m.under ? el("span.soft", {}, m.under) : "")), el("span.says", {}, m.says)),
    m.more?.length ? el("div.more2", {}, m.more) : "");
}
const headOf = (n) => { const no = route().steps[n - 1].no.split(".")[0]; return route().steps.find((y) => y.no === no); };
/** The main step that the step you are at stands in, when you look inside one. */
const groupOf = (n) => { const x = route().steps[n - 1]; return x?.depth && headOf(n) ? x.no.split(".")[0] : ""; };
const innerOf = (n) => { const x = route().steps[n - 1]; return x && !x.depth ? route().steps.filter((y) => y.depth && y.no.startsWith(`${x.no}.`)) : []; };
/** How each step of this route differs from the old code, when the page shows a change. */
function diffNow(r) {
  const w = D.review?.walks?.find((x) => x.test === r.test), out = {};
  w?.rows.forEach((row) => { if (row.now !== null) { const step = w.after[row.now]; out[step.no] = row.is === "same" ? (ranChanged(step) ? "ran" : "") : row.is; } });
  return out;
}
const DIFF = { ran: ["main", "ran changed lines"], changed: ["warn", "different now"], added: ["good", "new step"], removed: ["bad", "gone"] };

function machines(r) {
  const group = groupOf(at.step), forks = leaving(), apart = diffNow(r);
  const steps = r.steps.filter((x) => (group ? x.depth && x.no.startsWith(`${group}.`) : !x.depth));
  const out = steps.map((x) => {
    const st = D.stations[x.station], f = face(x.station), inner = innerOf(x.n), broke = inner.some((y) => y.raised), ways2 = forks[x.n]?.length;
    return { id: x.station, n: x.n, no: x.no, icon: f.icon, tone: f.tone, name: st.name, under: D.areas[st.area]?.name, says: x.says || cap(words(x.fn.split(".").at(-1))), on: () => pickStep(x.n),
      more: [inner.length ? el(`button.tag2${broke ? ".bad" : ""}`, { title: "Look inside this step (↓)", on: () => (stop(), go({ step: inner[0].n })) }, icon(broke ? "breaks" : "inside"), broke ? "Fails inside" : `${inner.length} inside`) : "",
        x.raised ? el("span.tag2.bad", {}, icon("breaks"), "Failed") : "", x.keeps ? el("span.tag2", { title: `It ${x.keeps} something here` }, icon("database"), cap(x.keeps)) : "", x.unlogged ? el("span.tag2.warnt2", { title: "No log line tells of this" }, icon("log"), "Not logged") : "",
        ways2 ? el("button.tag2.warnt2", { title: "From here it can also go another way", on: () => view("routes") }, icon("fork"), many(ways2, "other way")) : "", DIFF[apart[x.no]] ? el(`span.tag2.${DIFF[apart[x.no]][0]}`, {}, icon("differs"), DIFF[apart[x.no]][1]) : ""].filter(Boolean) };
  });
  if (group) return out;
  const wrong = r.result !== "passed" || r.differs;
  return [{ id: "@", n: 0, icon: "person", tone: "var(--ink)", name: r.who ? cap(r.who) : "Nobody it knows", under: "The start", says: r.starts || "Nothing arrived", on: () => pickStep(0) }, ...out,
    { id: "@", n: last(), icon: wrong ? "breaks" : r.kind, tone: wrong ? "var(--bad)" : "var(--ink)", name: "The answer", under: D.kinds[r.kind]?.means || "", says: r.ends, on: () => pickStep(last()) }];
}
/** The first press goes to a step, the second one opens it. */
const pickStep = (n) => (stop(), at.step === n ? view("step") : go({ step: n }));

/** What lies on the belt in front of the machine you are at. */
function parcel(r) {
  const x = r.steps[at.step - 1], two = (tag, says, tone = "") => el(`p${tone}`, {}, el("span.tag3", {}, tag), el("b", {}, cut(says, 84)));
  if (!x) return at.step ? [two("said", r.ends)] : [two("asks", r.starts || "Nothing arrived")];
  const got = x.carried || x.in.fields.slice(0, 2).map(([k, v]) => `${words(k)} ${v}`).join(", ") || (x.in.type ? words(x.in.type) : "nothing to carry");
  return [two("gets", got), x.raised ? two("fails", x.raised.says, ".bad.back2") : x.returned ? two("gives", x.returned, ".back2") : ""];
}

let lineFor = "";
const watch = new ResizeObserver(() => fit());
/** Draws the line, or moves along it when it is the same one. */
function paintLine() {
  const r = route(), box = $(".belt");
  if (!box) return;
  const group = groupOf(at.step), key = `${r.test}|${r.when}|${group}|${at.scenario}`;
  if (key !== lineFor || !box.firstChild) {
    lineFor = key; watch.disconnect(); watch.observe(box);
    fill(box, el("div.rail", {}, machines(r).map(machine), el("div.band", { "aria-hidden": "true" }), el("div.parcel", { "aria-hidden": "true" })));
    box.classList.add("still");
  }
  for (const m of box.querySelectorAll(".machine")) {
    const n = +m.dataset.n;
    m.classList.toggle("now", n === at.step); m.classList.toggle("been", n < at.step);
    m.querySelector(".front").setAttribute("aria-current", n === at.step ? "step" : "false");
  }
  const card = box.querySelector(".parcel");
  if (card.dataset.at !== String(at.step)) { card.dataset.at = at.step; fill(card, parcel(r)); }
  fit();
  requestAnimationFrame(() => requestAnimationFrame(() => box.classList.remove("still")));
}
/** Moves the line so that the machine you are at is in view, with its neighbours. */
function fit() {
  const box = $(".belt"), rail = box?.querySelector(".rail"), m = box?.querySelector(".machine.now");
  if (!m) return;
  const room = box.clientWidth, wide = rail.scrollWidth, mid = m.offsetLeft + m.offsetWidth / 2, most = room - wide;
  const x = wide <= room ? most / 2 : Math.min(0, Math.max(most, room / 2 - mid));
  rail.style.transform = `translateX(${Math.round(x)}px)`;
  const card = box.querySelector(".parcel"), half = Math.min(card.offsetWidth, room - 16) / 2;
  card.style.left = `${Math.round(Math.min(Math.max(mid, half + 8), Math.max(wide - half - 8, half + 8)))}px`;
}
