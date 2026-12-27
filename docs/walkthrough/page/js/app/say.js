// Values and calls, said in a few words.
import { h, p } from "../dom.js";

export const cut = (text, most = 70) => {
  const all = String(text ?? "");
  return all.length > most ? `${all.slice(0, most - 1)}…` : all;
};
const parsed = (text) => {
  try {
    return JSON.parse(text);
  } catch {
    return text.slice(1, 40);
  }
};
const text = (value) => {
  if (/^[{[]/.test(value)) return brief(parsed(value));
  return /^[0-9a-f]{24,}$/.test(value) ? `${value.slice(0, 8)}…` : `“${cut(value, 40)}”`;
};
const item = (value) => value?.$item?.split("@")[0];
const list = (values) =>
  values
    .slice(0, 4)
    .map((x) => (typeof x === "object" && x ? (item(x) ?? x.$type ?? "…") : x))
    .join(", ") || "an empty list";
const DULL = /^\$|digest|format|^now|_at$|_s$|_id$/;
function thing(value) {
  const named = item(value) ?? value.$object ?? value.$function;
  if (named) return named;
  const fields = Object.entries(value)
    .filter(([name, x]) => !DULL.test(name) && x !== null && x !== "" && typeof x !== "object")
    .slice(0, 3)
    .map(([name, x]) => `${name.replaceAll("_", " ")}: ${typeof x === "boolean" ? (x ? "yes" : "no") : cut(x, 26)}`);
  return fields.join(", ") || (value.$type ?? "a set of values");
}
export function brief(value) {
  if (value === undefined || value === null) return "nothing";
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "string") return text(value);
  if (typeof value !== "object") return String(value);
  return Array.isArray(value) ? list(value) : thing(value);
}
export const given = (call) => {
  const all = Object.entries(call.args ?? {}).filter(([name]) => name !== "deadline_s");
  return cut(all.map(([name, value]) => `${name.replaceAll("_", " ")} ${brief(value)}`).join(", ") || "nothing", 110);
};
export const gave = (call) => (call.raised ? `an error, ${call.raised.type}` : brief(call.result));

// One call, as two small paragraphs.
export const callCard = (call) =>
  h(
    "div.gdp",
    h("div", h("h4", "Got"), p(given(call))),
    h("div", h("h4", "Gave back"), p(gave(call))),
  );
