// Opens the built page in Node: its real HTML and its real scripts, without a browser and without drawing anything.
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import { JSDOM } from "jsdom";

const BUILD = new URL("../build/", import.meta.url);
const html = fs.readFileSync(new URL("index.html", BUILD), "utf8").replace(/<script type="module".*?<\/script>/, "");
const dom = new JSDOM(html, { url: `https://walkthrough.test/${process.env.HASH ?? ""}` });
const view = dom.window;

// A graphics card that says yes to everything. The picture itself is not checked here.
const names = {
  VERSION: 0x1f02,
  SHADING_LANGUAGE_VERSION: 0x8b8c,
  SCISSOR_BOX: 0xc10,
  VIEWPORT: 0xba2,
  ACTIVE_UNIFORMS: 0x8b86,
  ACTIVE_ATTRIBUTES: 0x8b89,
};
const boxes = [names.SCISSOR_BOX, names.VIEWPORT];
const texts = [names.VERSION, names.SHADING_LANGUAGE_VERSION];
const answers = {
  ...names,
  getContextAttributes: () => ({ alpha: true }),
  getExtension: () => ({}),
  getParameter: (name) => (texts.includes(name) ? "WebGL 2.0" : boxes.includes(name) ? [0, 0, 1200, 600] : 16),
  getShaderPrecisionFormat: () => ({ precision: 23, rangeMin: 127, rangeMax: 127 }),
  getShaderInfoLog: () => "",
  getProgramInfoLog: () => "",
  getProgramParameter: (_, name) => (name === names.ACTIVE_UNIFORMS || name === names.ACTIVE_ATTRIBUTES ? 0 : true),
  getShaderParameter: () => true,
  createTexture: () => ({}),
  createBuffer: () => ({}),
};
const card = new Proxy(answers, { get: (has, name) => has[name] ?? (/^[A-Z]/.test(String(name)) ? 0 : () => null) });
const pen = new Proxy(
  {},
  {
    get: (_, name) => (name === "measureText" ? (text) => ({ width: text.length * 8 }) : () => ({ addColorStop() {} })),
    set: () => true,
  },
);
view.HTMLCanvasElement.prototype.getContext = (kind) => (kind === "2d" ? pen : card);
view.HTMLElement.prototype.scrollIntoView = () => {};
view.Element.prototype.getBoundingClientRect = function box() {
  return this.id === "stage" ? { left: 0, top: 0, width: 1200, height: 600 } : { left: 0, top: 0, width: 0, height: 0 };
};
view.document.fonts = { load: async () => [] };

export const errors = [];
const said = console.error;
console.error = (...words) => {
  errors.push(String(words[0]?.stack ?? words[0]));
  said(...words);
};
process.on("unhandledRejection", (error) => errors.push(String(error?.stack ?? error)));

let waiting = [];
let now = 0;
const offered = {
  requestAnimationFrame: (work) => waiting.push(work),
  matchMedia: () => ({ matches: false }),
  ResizeObserver: class {
    observe() {}
  },
  Path2D: class {},
  devicePixelRatio: 1,
  scrollTo: () => {},
  innerWidth: 1280,
  self: globalThis,
  window: view,
  addEventListener: view.addEventListener.bind(view),
};
for (const name of [
  "document",
  "location",
  "localStorage",
  "history",
  "Node",
  "HTMLElement",
  "Event",
  "KeyboardEvent",
  "MouseEvent",
])
  offered[name] = view[name];
for (const [name, value] of Object.entries(offered))
  Object.defineProperty(globalThis, name, { value, configurable: true, writable: true });
const network = globalThis.fetch;
globalThis.fetch = async (address, asked) =>
  asked?.method === "POST"
    ? network(new URL(new URL(address).pathname.split("/").pop(), process.env.SERVED), {
        ...asked,
        headers: { Origin: new URL(process.env.SERVED).origin },
      })
    : {
        ok: true,
        json: async () => JSON.parse(fs.readFileSync(fileURLToPath(address), "utf8")),
      };

// Let the page live for some seconds, in steps of a twentieth.
export function run(seconds) {
  for (let step = 0; step < seconds * 20 && waiting.length; step++) {
    const work = waiting;
    waiting = [];
    now += 50;
    for (const one of work) one(now);
  }
}
export const $ = (id) => view.document.getElementById(id);
export const wait = (ms) => new Promise((done) => setTimeout(done, ms));
export const click = (element) => element.dispatchEvent(new view.MouseEvent("click", { bubbles: true }));
export const key = (name) =>
  view.document.body.dispatchEvent(new view.KeyboardEvent("keydown", { key: name, bubbles: true, cancelable: true }));
export const page = await import(new URL("js/atlas/page.js", BUILD));
await page.ready;
