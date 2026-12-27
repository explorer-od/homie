// What a part holds: its functions, files and folders, and the inner parts of its functions.
import { W, get } from "../atlas/nodes.js";

const HOLDERS = ["class", "module", "machine"];
export function functionsIn(id, deep = 3) {
  const n = get(id);
  if (!n || deep < 0) return [];
  if (n.kind === "function") return [n];
  if (n.kind === "block") return [get(n.fn)];
  if (!HOLDERS.includes(n.kind)) return [];
  return [...new Set(n.inside.flatMap((x) => functionsIn(x, deep - 1)))].filter((x) => !x.test);
}

export function modulesOf(n) {
  if (n.kind === "machine") {
    const files = n.inside.map((x) => get(x)?.file).filter((file) => file?.endsWith(".py"));
    return [...new Set(files)].map((file) => get(`m:${file}`));
  }
  return n.kind === "module" ? [n] : [];
}

export function foldersOf(n) {
  const named = (spec) => {
    const folder = spec.replace(/\/?SPEC\.md$/, "");
    return get(folder ? `f:${folder}` : "root");
  };
  let found = [];
  if (n.kind === "folder") found = [n];
  else if (n.kind === "dept") found = n.folders.map((folder) => get(`f:${folder}`));
  else if (n.spec) found = [named(n.spec)];
  else if (n.kind === "machine") {
    const specs = new Set(modulesOf(n).map((m) => m.spec));
    for (const id of n.inside) if (id.startsWith("f:")) specs.add(get(id).spec);
    found = [...specs].map(named);
  }
  return found.filter(Boolean);
}

// An inner part and everything in it, each with its place.
export function everything(block, place = "") {
  const at = (name, i) => (place ? `${place}.${name}.${i}` : `${name}.${i}`);
  return [
    [block, place],
    ...["in", "else", "end", "group"].flatMap((name) =>
      (block[name] ?? []).flatMap((inner, i) => everything(inner, at(name, i))),
    ),
    ...(block.on ?? []).flatMap((caught, k) => [
      [{ k: "catch", t: caught.t, l: caught.l }, place],
      ...caught.in.flatMap((inner, i) => everything(inner, at(`on${k}`, i))),
    ]),
  ];
}

// The inner parts of some kinds, such as loops and locks, in everything a part holds.
export const innerOf = (n, kinds) =>
  n.kind === "block"
    ? []
    : functionsIn(n.id).flatMap((f) =>
        (W.flow.flow[f.id] ?? [])
          .flatMap((block, i) => everything(block, String(i)))
          .filter(([block]) => kinds.includes(block.k))
          .map(([block, place]) => ({ id: `b:${f.id}@${place}`, f, block })),
      );
