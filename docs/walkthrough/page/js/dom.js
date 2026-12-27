// Small helpers for building the panels. Text always goes in as text, never as markup.
export function h(tag, props = {}, ...kids) {
  const [name, ...cls] = tag.split("."),
    el =
      name === "svg" || SVG.has(name)
        ? document.createElementNS("http://www.w3.org/2000/svg", name)
        : document.createElement(name || "div");
  if (cls.length) el.setAttribute("class", cls.join(" "));
  if (props === null || typeof props !== "object" || props instanceof Node || Array.isArray(props)) {
    kids.unshift(props);
    props = {};
  }
  for (const [k, v] of Object.entries(props)) {
    if (v === undefined || v === null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "value" || k === "checked" || k === "disabled" || k === "hidden") el[k] = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(
    ...kids
      .flat(Infinity)
      .filter((x) => x !== null && x !== undefined && x !== false)
      .map((x) => (x instanceof Node ? x : String(x))),
  );
  return el;
}
const SVG = new Set(["title", "g", "rect", "circle", "path", "text", "line", "polygon"]);
export const p = (...t) => h("p", {}, ...t),
  btn = (label, onclick, more = {}) =>
    h(more.class ? `button.${more.class}` : "button", { type: "button", onclick, ...more, class: null }, label);

// A value as a tree that opens and closes.
export function tree(value, name = "", open = 1) {
  const key = name === "" ? [] : [h("b", name), ": "];
  if (value === null || typeof value !== "object")
    return h(
      "div.leaf",
      ...key,
      h(typeof value === "string" ? "span.str" : "span.num", typeof value === "string" ? `"${value}"` : String(value)),
    );
  const type =
    value.$type ??
    (value.$ability
      ? "Ability"
      : value.$item
        ? "Item"
        : value.$phrase
          ? "Phrase"
          : value.$function
            ? "function"
            : (value.$object ?? ""));
  const rows = Array.isArray(value)
    ? value.map((v, i) => [String(i), v])
    : Object.entries(value).filter(([k]) => k !== "$type");
  if (value.$object || value.$function)
    return h("div.leaf", ...key, h("span.c", `(${value.$object ?? value.$function})`));
  if (!rows.length) return h("div.leaf", ...key, Array.isArray(value) ? "[ ] empty" : "{ } empty");
  return h(
    "details",
    { open: open > 0 },
    h(
      "summary",
      ...key,
      h(
        "span.soft",
        Array.isArray(value)
          ? `${rows.length} item${rows.length === 1 ? "" : "s"}`
          : type || `${rows.length} field${rows.length === 1 ? "" : "s"}`,
      ),
    ),
    ...rows.map(([k, v]) => tree(v, k, open - 1)),
  );
}

export const badge = (state) =>
  h(
    `span.badge.${{ built: "built", "partly built": "partly", undecided: "open" }[state] ?? "planned"}`,
    { built: "Built", "partly built": "Partly built", undecided: "Undecided" }[state] ?? "Not yet built",
  );
