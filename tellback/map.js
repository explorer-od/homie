// ---- the map: who asks, what they touch, and the parts inside

const WIDE = 1180, LEFT = 118, ROW = { bar: 218, b: 300, c: 418 }, TALL = { bar: 34, b: 54, c: 50 };
let place = {}, ways = {};

function layout(r) {
  const legs = [], deep = [];
  const keeper = r.steps.find((x) => x.keeper)?.station;
  for (const x of r.steps) if (x.station !== keeper && !x.depth && !legs.includes(x.station)) legs.push(x.station);
  const met = [...r.steps.map((x) => x.station), ...r.steps.flatMap((x) => x.asked.map((a) => a.station))];
  for (const id of met) if (id !== keeper && !legs.includes(id) && !deep.includes(id)) deep.push(id);
  place = {};
  const pitch = Math.min(150, (WIDE - LEFT) / Math.max(legs.length, 6)), w = Math.min(pitch - 12, 124);
  legs.forEach((id, i) => (place[id] = { x: LEFT + pitch * (i + 0.5), y: ROW.b, w, h: TALL.b, row: "b" }));
  const wide = Math.min(180, (WIDE - LEFT) / Math.max(deep.length, 1));
  deep.forEach((id, i) => (place[id] = { x: LEFT + (WIDE - LEFT - wide * deep.length) / 2 + wide * (i + 0.5), y: ROW.c, w: 132, h: TALL.c, row: "c", lane: i }));
  const before = keeper ? legs.indexOf(r.steps[r.steps.findIndex((x) => x.station === keeper) - 1]?.station) : -1;
  if (keeper) {
    const from = LEFT + pitch * (before + 1) + 6;
    place[keeper] = { x: 0, from, to: LEFT + pitch * legs.length - 6, y: ROW.bar, h: TALL.bar, row: "bar" };
  }
  place["@"] = { x: LEFT + 6, w: pitch * 2 - 12, y: 116, h: 54, row: "touch" };
  return { legs, deep, keeper };
}
/** The points of the line from one part to another. Lines run in the gaps between the rows, never behind a box. */
function line(from, to) {
  const a = place[from], b = place[to];
  if (!a || !b) return [];
  if (a.row === "touch") return b.row === "bar" ? [[b.from + 20, a.y + a.h], [b.from + 20, b.y]] : [[b.x - 14, a.y + a.h], [b.x - 14, b.y]];
  if (a.row === "bar") return b.row === "b" ? [[b.x, a.y + a.h], [b.x, b.y]] : [[a.to + 3, a.y + a.h / 2], [a.to + 3, 366 + 6 * b.lane], [b.x, 366 + 6 * b.lane], [b.x, b.y]];
  if (b.row === "bar") return [[a.x + 14, a.y], [a.x + 14, b.y + b.h / 2], [b.from, b.y + b.h / 2]];
  if (a.row === "c" && b.row === "c" && Math.abs(a.lane - b.lane) === 1) { const d = Math.sign(b.x - a.x); return [[a.x + d * a.w / 2, a.y + a.h / 2], [b.x - d * b.w / 2, b.y + b.h / 2]]; }
  const lane = 366 + 6 * (b.row === "c" ? b.lane : a.lane ?? 0), dx = a.row === "b" ? 10 : -10;
  return [[a.x + dx, a.row === "b" ? a.y + a.h : a.y], [a.x + dx, lane], [b.x, lane], [b.x, b.row === "b" ? b.y + b.h : b.y]];
}
const path = (points) => points.map((p, i) => (i ? "L" : "M") + p.join(" ")).join("");
const middle = (id) => { const p = place[id]; return p.row === "bar" ? [p.from + 20, p.y + p.h / 2] : p.row === "touch" ? [p.x + 40, p.y + p.h / 2] : [p.x, p.y]; };

function box(id, x, y, w, h, title, under, glyph, more = "") {
  return draw("g", { class: `box ${more}`, "data-id": id, tabindex: 0, role: "button", "aria-label": title }, draw("title", {}, D.stations[id]?.job || title), draw("rect", { x, y, width: w, height: h, rx: 9 }),
    icon(glyph, { x: x + 9, y: y + (under ? 8 : h / 2 - 8), width: 16, height: 16 }),
    draw("text", { class: under ? "s" : "t", x: x + 30, y: y + (under ? 21 : h / 2 + 5) }, under || title), under ? draw("text", { class: "t", x: x + 10, y: y + h - 12 }, title) : "");
}
function talk(x, y, w, text, id) {
  return draw("g", { class: "talk", id }, draw("rect", { x, y, width: w, height: 40, rx: 12 }), draw("text", { class: "t", x: x + 14, y: y + 25 }, cut(text, Math.floor((w - 24) / 7.4))));
}
function stage(r) {
  const { legs, deep, keeper } = layout(r), all = draw("svg", { class: "map", viewBox: `0 0 ${WIDE} 486`, role: "group", "aria-label": "The way of the request" });
  const band = (y, h, n, name, means) => [draw("rect", { class: "band", x: 0, y, width: WIDE, height: h, rx: 12 }), draw("text", { class: "layer", x: 14, y: y + 26 }, `${n}  ${name}`), draw("text", { class: "s", x: 14, y: y + 45 }, means)];
  all.append(...[band(8, 88, 1, "Outside", "asked, answered"), band(104, 78, 2, "Who", "as found out"), band(190, 290, 3, `In ${D.name}`, "what happens")].flat());
  all.append(icon("person", { x: LEFT + 8, y: 30, width: 34, height: 34 }), talk(LEFT + 54, 26, 290, r.starts || "Nothing arrived", "said"), talk(LEFT + 366, 26, 420, r.ends, "heard"));
  const t = place["@"];
  all.append(box("@", t.x, t.y, t.w, t.h, r.who || "Nobody it knows", "", "person"));
  ways = {};
  const paths = draw("g");
  for (const x of r.steps) {
    const from = x.by?.station || "@", key = `${from}>${x.station}`;
    if (!ways[key]) paths.append((ways[key] = draw("path", { class: "way", d: path(line(from, x.station)) })));
  }
  all.append(paths);
  if (keeper) {
    const k = place[keeper], st = D.stations[keeper];
    all.append(draw("g", { class: "box", "data-id": keeper, tabindex: 0, role: "button" }, draw("title", {}, st.job), draw("rect", { x: k.from, y: k.y, width: k.to - k.from, height: k.h, rx: 9 }), icon(face(keeper).icon, { x: k.from + 34, y: k.y + 9, width: 16, height: 16 }), draw("text", { class: "t", x: k.from + 58, y: k.y + 22 }, st.name), draw("text", { class: "s", x: k.from + 58 + st.name.length * 8 + 10, y: k.y + 22 }, "keeps the order: it asks each part below in turn")));
  }
  for (const id of [...legs, ...deep]) { const p = place[id], st = D.stations[id]; all.append(box(id, p.x - p.w / 2, p.y, p.w, p.h, st.name, D.areas[st.area]?.name, face(id).icon)); }
  all.append(draw("g", { id: "nums" }), draw("g", { class: "dot", id: "dot" }, draw("circle", { r: 7 })), draw("g", { id: "card", role: "button", tabindex: 0 }));
  held = undefined;
  all.querySelector("#card").addEventListener("click", open);
  for (const b of all.querySelectorAll(".box")) { const show2 = () => { const x = r.steps.find((y) => y.station === b.dataset.id && y.n >= at.step) || r.steps.find((y) => y.station === b.dataset.id); x ? pickStep(x.n) : part(b.dataset.id); }; b.addEventListener("click", show2); b.addEventListener("keydown", (e) => e.key === "Enter" && show2()); }
  return all;
}
/** Colours the map for the step you are at: where the request has been, where it is, who was asked. */
function paint() {
  const r = route(), x = r.steps[at.step - 1], been = new Set(r.steps.slice(0, at.step).map((y) => y.station)), asked = new Set((x?.asked || []).map((a) => a.station));
  const broke = new Set(r.steps.slice(0, at.step).filter((y) => y.raised).map((y) => y.station));
  for (const b of document.querySelectorAll(".map .box")) {
    const id = b.dataset.id;
    b.classList.toggle("been", been.has(id)); b.classList.toggle("now", x?.station === id); b.classList.toggle("asked", asked.has(id) && x?.station !== id);
    b.classList.toggle("broke", broke.has(id) && (x?.station === id || at.step === last() || !r.steps.slice(0, at.step).some((y) => y.station === id && !y.raised)));
  }
  for (const w of Object.values(ways)) w.setAttribute("class", "way");
  r.steps.slice(0, at.step).forEach((y) => ways[`${y.by?.station || "@"}>${y.station}`]?.setAttribute("class", `way been${y.raised ? " broke" : ""}`));
  const nums = {};
  for (const y of r.steps) if (place[y.station]) (nums[y.station] ??= []).push(y);
  // Only the few numbers around this step fit on a box. The others are counted.
  for (const [id, list] of Object.entries(nums)) if (list.length > 4) {
    const i = Math.min(Math.max(0, list.findLastIndex((y) => y.n <= at.step) - 1), list.length - 3);
    nums[id] = [...list.slice(i, i + 3), { n: list.at(-1).n, no: `+${list.length - 3}` }];
  }
  $("#nums").replaceChildren(...Object.entries(nums).flatMap(([id, list]) => list.map((y, i) => {
    const p = place[id], cx = p.row === "bar" ? p.from + 18 : p.x + p.w / 2 - 12 - 25 * (list.length - 1 - i), cy = p.row === "bar" ? p.y + 17 : p.y - 5, wide = y.no.length > 2;
    return draw("g", { class: `num ${y.n > at.step ? "wait" : y.raised ? "broke" : ""}` }, draw("circle", { cx, cy, r: wide ? 12 : 10 }), draw("text", { x: cx, y: cy + 4 }, y.no));
  })));
  $("#said").setAttribute("class", `talk${at.step === 0 ? " new" : ""}`);
  $("#heard").setAttribute("class", `talk${at.step === last() ? (r.caught.length ? " broke" : " new") : ""}`);
  $("#heard").style.opacity = at.step === last() ? 1 : 0;
}
/** The way there from the step before: first back with what was found, then on with what is passed. */
function legsTo(n) {
  const r = route(), x = r.steps[n - 1], out = [];
  const open = [];
  r.steps.slice(0, n - 1).forEach((y) => { while (open.length && open.at(-1).station !== (y.by?.station || "@")) open.pop(); open.push(y); });
  const target = x ? x.by?.station || "@" : "@";
  while (open.length && open.at(-1).station !== target) { const y = open.pop(); out.push({ points: line(y.by?.station || "@", y.station).slice().reverse(), parcel: y.raised ? { broke: y.raised } : y.out }); }
  if (x) out.push({ points: line(target, x.station), parcel: x.in });
  return out;
}
let moving = 0, held = null;
/** What travels, drawn as a card: its contract if it has one, and its main values. Press it to open it. */
function load(parcel) {
  if (parcel === held) return;
  held = parcel;
  const card = $("#card"), broke = parcel?.broke, rows = broke ? [["", broke.says]] : parcel?.fields || [];
  const title = broke ? words(broke.$type) : (parcel?.contract || (parcel?.type ? `inside: ${words(parcel.type)}` : rows.length ? "plain values" : ""));
  card.style.display = title ? "" : "none";
  card.setAttribute("class", broke ? "broke" : parcel?.contract ? "message" : "inside");
  const wide = Math.min(280, Math.max(title.length * 7.2 + 44, ...rows.map(([k, v]) => (words(k).length + cut(v, 26).length) * 6.7 + 34)));
  card.replaceChildren(draw("rect", { class: "back", width: wide, height: 27 + rows.length * 18 + (rows.length ? 6 : 0), rx: 9 }), draw("rect", { class: "head", width: wide, height: 24, rx: 9 }), icon(broke ? "breaks" : parcel?.contract ? "letter" : "part", { x: 8, y: 5, width: 14, height: 14 }), draw("text", { class: "h", x: 28, y: 16.5 }, title),
    ...rows.map(([k, v], i) => draw("text", { class: "f", x: 10, y: 41 + i * 18 }, draw("tspan", { class: "k" }, k ? `${words(k)}  ` : ""), draw("tspan", {}, cut(v, 26)))));
  card.dataset.wide = wide; card.dataset.tall = 27 + rows.length * 18 + 6;
}
function put([x, y], parcel) {
  load(parcel);
  const card = $("#card"), wide = +card.dataset.wide, tall = +card.dataset.tall, left = Math.min(Math.max(x + 14, LEFT), WIDE - wide - 4), top = Math.max(6, y - tall - 12);
  $("#dot").setAttribute("transform", `translate(${x} ${y})`); $("#dot").setAttribute("class", `dot${parcel?.broke ? " broke" : ""}`);
  card.setAttribute("transform", `translate(${left} ${top})`);
}
function settleMap() {
  cancelAnimationFrame(moving); moving = 0;
  if (at.view !== "play" || !route()) return;
  const r = route(), x = r.steps[at.step - 1];
  paint();
  $("#dot").style.display = at.step === last() ? "none" : ""; if (at.step === last()) load(null);
  if (x) { const end = line(x.by?.station || "@", x.station).at(-1) || middle(x.station); put(end, x.raised ? { broke: x.raised } : x.in); } else if (!at.step) put([place["@"].x + 40, place["@"].y + 27], null);
}
function travelMap(then) {
  cancelAnimationFrame(moving);
  const legs = legsTo(at.step).filter((l) => l.points.length), r = route();
  if (calm || !legs.length) { settleMap(); return then?.(); }
  $("#dot").style.display = "";
  const pieces = legs.flatMap((l) => l.points.slice(1).map((p, i) => ({ a: l.points[i], b: p, l, d: Math.hypot(p[0] - l.points[i][0], p[1] - l.points[i][1]) })));
  const whole = pieces.reduce((n, p) => n + p.d, 0), time = Math.min(2600, 500 + whole * 1.7) / speed, start = performance.now();
  $("#dot").dataset.busy = "1";
  (function tick(now) {
    let gone = Math.min(1, (now - start) / time) * whole;
    const done = gone >= whole;
    const p = pieces.find((q) => (gone <= q.d ? true : ((gone -= q.d), false))) || pieces.at(-1), part = p.d ? Math.min(1, gone / p.d) : 1;
    put([p.a[0] + (p.b[0] - p.a[0]) * part, p.a[1] + (p.b[1] - p.a[1]) * part], p.l.parcel);
    if (done) { settleMap(); then?.(); } else moving = requestAnimationFrame(tick);
  })(start);
}

/** Opens what is on the line now. */
function open() {
  const p = held;
  if (!p) return;
  stop();
  if (p.broke) return panel(el("p.soft", {}, "An error travels back"), el("h2", {}, words(p.broke.$type)), el("p.big.bad", {}, p.broke.says));
  if (p.contract) return message(D.contracts[p.contract], p.held);
  return p.type ? kindOf(p.type) : panel(el("p.soft", {}, "Plain values, no contract"), el("h2", {}, "What it got"), value(Object.fromEntries(p.fields)));
}

