// Small pieces that every sheet is made of.
import { h, p } from "../dom.js";
import { KINDS, W, get } from "../atlas/nodes.js";

const TAG = {
  "partly built": ["part", "Partly built"],
  planned: ["plan", "Not built yet"],
  ok: ["ok", "Works today"],
  part: ["part", "Partly built"],
  plan: ["plan", "Designed, not built"],
  works: ["ok", "Works in simulation"],
  design: ["plan", "Designed, not built"],
  open: ["new", "Open question"],
  unbuilt: ["plan", "Not built"],
  partly: ["part", "Partly built"],
  faulty: ["bad", "Goes wrong"],
  blocked: ["part", "A rule forbids it"],
};
export const tag = (state) => {
  const [tone, says] = TAG[state] ?? [
    /^built/i.test(state) ? "ok" : /^part/i.test(state) ? "part" : "plan",
    state.split(/[(;.]/)[0].trim(),
  ];
  return h(`span.tag.${tone}`, says);
};
const COLOUR = {
  contract: "outside",
  table: "storage",
  state: "storage",
  touch: "device",
  part: "device",
  firmware: "device",
  port: "port",
  wire: "port",
};
for (const kind of ["dept", "layer", "home", "machine"]) COLOUR[kind] = "station";
export const kindOf = (n) => n.color ?? COLOUR[n.kind] ?? "people";
export const iconOf = (n) => n.icon ?? KINDS[n.kind]?.[0] ?? "file";
export const short = (n) => (n.kind === "function" && n.owner ? `${n.owner}.${n.name}` : n.name);
export const code = (text) => h("code", text);
export const many = (count, one) => `${count} ${one}${count === 1 ? "" : "s"}`;
export const between = (items, sign) => items.flatMap((one, i) => (i ? [sign, one] : [one]));

// A name that opens the thing it names.
export const linker = (open) => (id, label) => {
  const n = get(id);
  if (!n) return label ?? id;
  const go = (event) => {
    event.stopPropagation();
    open(id);
  };
  return h("button.link", { type: "button", "data-go": id, onclick: go }, label ?? n.name);
};

const SHOWN = 10;
export function list(go, ids) {
  const row = (id) => {
    const n = get(id);
    return h("li", go(id, short(n)), n.says ? h("span", ` ${n.says}`) : "");
  };
  const known = [...new Set(ids)].filter(get);
  if (known.length <= SHOWN + 2) return h("ul.plain", ...known.map(row));
  return h(
    "div",
    h("ul.plain", ...known.slice(0, SHOWN).map(row)),
    h(
      "details",
      h("summary", `${known.length - SHOWN} more`),
      h("ul.plain", ...known.slice(SHOWN).map(row)),
    ),
  );
}

export const dl = (rows) =>
  h(
    "dl.rows",
    ...rows.filter(([, v]) => v !== null && v !== undefined && v !== "").map(([a, b]) => h("div", h("dt", a), h("dd", b))),
  );

// Something that takes a moment, made when its part of the sheet is opened.
export function lazy(make) {
  const box = h("div", p("One moment."));
  let begun = false;
  box.run = async () => {
    if (begun) return;
    begun = true;
    try {
      box.replaceChildren(await make());
    } catch (error) {
      console.error(error);
      box.replaceChildren(p(`This could not be shown: ${error.message}`));
    }
  };
  queueMicrotask(() => {
    const fold = box.closest("details");
    if (fold && !fold.open) fold.addEventListener("toggle", box.run, { once: true });
    else box.run();
  });
  return box;
}

// A type as it stands in the code, with a link on every class of homie's.
export function typed(text, go) {
  const parts = text.split(/([A-Z]\w+)/).map((word) => {
    const hit = (W.byName.get(word) ?? []).find((id) => id.startsWith("c:") && !get(id).test);
    return hit ? go(hit, word) : word;
  });
  return h("code", ...parts);
}
