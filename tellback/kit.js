// ---- the toolkit: try colours, drawings and settings here, and take the lines with you

const TOKENS = { page: "Behind cards and bars", wash: "Behind the page", box: "Fields and small boxes", ink: "Words", soft: "Quiet words", line: "Thin lines", edge: "Edges", link: "Ways on the map", main: "What you can press", on_main: "Words on it", main_wash: "What is chosen", good: "It holds", good_wash: "Behind it", warn: "Needs a look", warn_wash: "Behind it", bad: "It fails", bad_wash: "Behind it", tone_1: "Area tone 1", tone_2: "Area tone 2", tone_3: "Area tone 3", tone_4: "Area tone 4", tone_5: "Area tone 5", tone_6: "Area tone 6" };
const READ_ON = [["ink", "page"], ["soft", "page"], ["soft", "wash"], ["main", "page"], ["on_main", "main"], ["good", "good_wash"], ["warn", "warn_wash"], ["bad", "bad_wash"]];
let trying = { kit: "", colours: {}, round: null, size: null, marks: {} }, usualStyle = null;
const root = document.documentElement, dash = (k) => k.replaceAll("_", "-");
const colourNow = (k) => getComputedStyle(root).getPropertyValue(`--${dash(k)}`).trim();
/** Puts on what you are trying. It stays in this page and changes no file. */
function wear() {
  const kit = D.kits.find((x) => x.name === trying.kit);
  root.style.cssText = kit ? kit.css : "";
  for (const [k, v] of Object.entries(trying.colours)) root.style.setProperty(`--${dash(k)}`, v);
  if (trying.round !== null) root.style.setProperty("--round", `${trying.round}px`);
  if (trying.size !== null) root.style.setProperty("--size", `${trying.size}px`);
}
function contrastOf(a, b) {
  const light = (c) => { const [r, g, bl] = [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16) / 255).map((p) => (p <= 0.04045 ? p / 12.92 : ((p + 0.055) / 1.055) ** 2.4)); return 0.2126 * r + 0.7152 * g + 0.0722 * bl; };
  const [dark, bright] = [light(colourNow(a)), light(colourNow(b))].sort((x, y) => x - y);
  return (bright + 0.05) / (dark + 0.05);
}
const baseOf = () => (getComputedStyle(root).colorScheme.includes("dark") ? "dark" : "light");
/** The lines to keep, each with the file that they belong in. */
function takeAway() {
  const out = [], look = [], set = Object.entries(trying.colours), own = Object.entries(trying.marks);
  if (trying.kit) out.push([".tellback/kit.toml", `use = "${trying.kit}"`]);
  if (trying.size !== null) look.push(`[text]\nsize = ${trying.size}`);
  if (trying.round !== null) look.push(`[shape]\nround = ${trying.round}`);
  if (set.length) look.push(`[colours.${baseOf()}]\n${set.map(([k, v]) => `${k} = "${v}"`).join("\n")}`);
  if (look.length) out.push([".tellback/look.toml", look.join("\n\n")]);
  if (own.length) out.push([".tellback/marks.toml", own.map(([id, m]) => `[[mark]]\npaths = [${JSON.stringify(id)}]${m.icon ? `\nicon = "${m.icon}"` : ""}${m.tone ? `\ntone = ${m.tone}` : ""}`).join("\n\n")]);
  return out;
}
function keepBox() {
  const all = takeAway(), hard = READ_ON.map(([a, b]) => [a, b, contrastOf(a, b)]).filter(([, , n]) => n < 4.5);
  return el("section.card.pad.keep", { "aria-live": "polite" }, el("h2", {}, "What you tried"), hard.map(([a, b, n]) => el("p.gap", {}, icon("breaks"), `${a} on ${b} is hard to read: ${n.toFixed(1)}, and it needs 4.5.`)),
    all.length ? [el("p.soft.small", {}, "Tellback never writes in your project. Put these lines in the file named above them."), all.map(([file, text]) => [el("h3", {}, file), el("pre", {}, el("div", {}, text)), el("button.ghost", { on: () => copy(text, "Lines copied") }, icon("copy"), "Copy")]), el("p", {}, el("button.more", { on: () => { trying = { kit: "", colours: {}, round: null, size: null, marks: {} }; Object.assign(D.marks, keptMarks); wear(); show(); } }, "Undo everything that I tried"))] : el("p.soft", {}, "Nothing yet. Try a toolkit, a colour or a drawing, and the lines to keep it appear here."));
}
let keptMarks = {};
const retry = () => { wear(); const y = scrollY; show(); scrollTo(0, y); };
const kitCard = (k) => el(`button.kitCard${trying.kit === k.name || (!trying.kit && k.used) ? ".on" : ""}`, { "aria-pressed": String(trying.kit ? trying.kit === k.name : k.used), on: () => { trying.kit = k.name; trying.colours = {}; trying.round = trying.size = null; retry(); } },
  el("span.sample", { style: k.css, "aria-hidden": "true" }, el("i.bar2"), [1, 2, 3, 4, 5, 6].map((n) => el("i.dot2", { style: `background:${toned(n)}` })), el("i.press", {}, "Aa")), el("b", {}, cap(k.name), k.used ? el("span.small.soft", {}, " in use") : ""), el("span.soft.small", {}, k.says));
function swatches() {
  return el("div.swatches", {}, Object.entries(TOKENS).map(([k, says]) => { const input = el("input", { type: "color", value: colourNow(k), "aria-label": `${k}: ${says}` }); input.addEventListener("input", () => { trying.colours[k] = input.value; wear(); fill($(".keepAt"), keepBox()); }); return el("label.swatch", {}, input, el("span", {}, el("b", {}, k), el("span.soft.small", {}, says))); }));
}
function slider(name, says, low, high) {
  const now2 = trying[name] ?? parseInt(getComputedStyle(root).getPropertyValue(`--${name}`), 10), out = el("b", {}, String(now2)), input = el("input", { type: "range", min: low, max: high, value: now2, "aria-label": says });
  input.addEventListener("input", () => { trying[name] = +input.value; out.textContent = input.value; wear(); fill($(".keepAt"), keepBox()); });
  return el("label.slider", {}, el("span", {}, says), input, out);
}
/** Choose a drawing and a tone for one area or part, and see it everywhere at once. */
function dress(id) {
  const set = (more) => { keptMarks[id] ??= { ...(D.marks[id] || {}) }; trying.marks[id] = { ...trying.marks[id], ...more }; D.marks[id] = { ...(D.marks[id] || {}), ...more }; side(); $(".marksAt")?.replaceWith(marksList()); fill($(".keepAt"), keepBox()); under.pop(); const box = $("aside .body"); fill(box, dressing(id, set)); };
  panel(dressing(id, set));
}
const dressing = (id, set) => [el("div.line", {}, glyph(id), el("h2", {}, D.areas[id]?.name || D.stations[id]?.name || id)), el("p.soft", {}, "Pick a tone and a drawing."), el("div.tones", { role: "group", "aria-label": "Tone" }, [1, 2, 3, 4, 5, 6].map((n) => el("button", { "aria-label": `Tone ${n}`, "aria-pressed": String(face(id).tone === toned(n)), style: `background:${toned(n)}`, on: () => set({ tone: n }) }))),
  el("div.drawings", {}, Object.keys(D.icons).map((k) => el("button", { title: k, "aria-label": k, "aria-pressed": String(face(id).icon === k), on: () => set({ icon: k }) }, icon(k), el("span.small", {}, k))))];
const marksList = () => el("div.marksAt.markRows", {}, Object.entries(D.areas).map(([id, a]) => { const parts = Object.values(D.stations).filter((x) => x.area === id && x.job); return el("div", {}, el("button.markKey", { on: () => dress(id) }, glyph(id), el("b", {}, a.name)), parts.map((p) => el("button.markKey.small", { on: () => dress(p.id) }, icon(face(p.id).icon), p.name))); }));
const settingRow = (name, says, now2, choices) => el("tr", {}, el("td", {}, el("code", {}, name)), el("td", {}, says), el("td", {}, el("code", {}, JSON.stringify(now2))), el("td.soft.small", {}, choices));
function kitPage() {
  const w = D.layout.walk;
  return [el("div.head", {}, el("div", {}, el("h1", {}, D.layout.names.kit), el("p.soft", {}, `Make these pages look like ${D.name}. Try anything here: it changes only this page until you copy the lines.`))),
    el("div.cols", {}, el("div", {},
      el("section.card.pad", {}, el("h2", {}, "Start from a toolkit"), el("p.soft.small", {}, "One file holds the colours, corners, words, drawings and marks. Put your own as .tellback/NAME.kit.toml, and share it between projects."), el("div.kitCards", {}, D.kits.map(kitCard))),
      el("section.card.pad", {}, el("h2", {}, "Colours and shape"), slider("round", "How round the corners are", 0, 24), slider("size", "Size of the words", 12, 24), swatches()),
      el("section.card.pad", {}, el("h2", {}, "Drawings and tones"), el("p.soft.small", {}, `${Object.keys(D.icons).length} drawings to choose from. Press an area or a part to give it another one. Add your own in .tellback/icons.toml.`), marksList()),
      el("section.card.pad", {}, el("h2", {}, "What stands where"), el("p.soft.small", {}, "Set these in .tellback/page.toml. What doesn't agree, the health of the parts and the log can be moved, but not left out."),
        el("table", {}, heads("Setting", "What it does", "Now", "You can choose"), settingRow("views", "Pages, in this order", D.layout.views, "home, plan, tests, health, kit"), settingRow("home", "The first page, in this order", D.layout.home, Object.keys(HOME).join(", ")), settingRow("walk.pictures", "How a walkthrough is drawn; the first opens", w.pictures, "line, map"), settingRow("walk.steps", "Where the player stops", w.steps, "main, every"), settingRow("walk.open", "Sections of the details that are open", w.open, "0 to 20"), settingRow("walk.details", "Sections of the details, in this order", w.details, Object.keys(SECTION).join(", ")), settingRow("names", "What the pages are called", D.layout.names, "any words"), settingRow("commands", "What a person types to run it again", D.layout.commands, "any command")))),
      el("div.keepAt", {}, keepBox()))];
}
