// Loads the page's data once each, when first needed.
const cache = new Map();
const base = new URL("../data/", import.meta.url);

export function load(name) {
  if (!cache.has(name)) {
    const file = `${name}.json`;
    const got = fetch(new URL(file, base)).then((answer) => {
      if (!answer.ok) throw new Error(`${file} answered ${answer.status}`);
      return answer.json();
    });
    got.catch(() => cache.delete(name));
    cache.set(name, got);
  }
  return cache.get(name);
}

// What this page was built from.
export const ABOUT = await load("about");
// The names of all departments and machines, in the order that numbers them, why each step exists, and what travels.
export const [NAMES, WHY, TRAVELS] = await Promise.all([load("names"), load("steps"), load("wires")]);
export const REPO = "https://github.com/explorer-od/homie";

export function github(file, from, to) {
  const lines = from ? `#L${from}${to && to !== from ? `-L${to}` : ""}` : "";
  return `${REPO}/blob/${ABOUT.commit}/${file}${lines}`;
}

// The text of any file of homie. Tests are only fetched when one is asked for.
export async function source(file) {
  const text = (await load("sources"))[file];
  return text ?? (/test/.test(file) ? (await load("tests"))[file] : undefined);
}

// Asks the server on this computer to run the homie in this folder.
export async function ask(what, given) {
  let answer;
  try {
    answer = await fetch(new URL(`../${what}`, base), { method: "POST", body: JSON.stringify(given) });
  } catch {
    throw new Error("The walkthrough is no longer running. Start docs/walkthrough/open again.");
  }
  const found = await answer.json().catch(() => ({ error: `It answered ${answer.status}.` }));
  if (!answer.ok) throw new Error(found.error);
  return found;
}
