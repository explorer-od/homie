// The way in: a start card, one request followed through all layers, and a small map of what has been seen.
import { h, p, btn } from "../dom.js";
import { W, get, noOf } from "./nodes.js";

const KEPT = "homie-walkthrough-seen";

// One request, from the hand to the list and back. `at` says what the picture shows, the rest is said beside it.
export const TOUR = [
  {
    at: { layer: "real", sc: "add", t: 0.5 },
    say: "Asha holds the bathroom patch and says “Shampoo is over”.",
    more: "homie listens only while a patch is held. So she decides when it hears her.",
  },
  {
    at: { layer: "touch", tp: "bathroom", fw: "press" },
    say: "This is the patch in her hand.",
    more: "It has a button, a microphone, a speaker and a light. Its program is designed, but not built yet. In the runs a stand-in plays it.",
  },
  {
    at: { layer: "touch", tp: "bathroom", fw: "send" },
    say: "The patch sends the words with its own key.",
    more: "The message goes over the home's network to homie's own small computer.",
  },
  {
    at: { layer: "inside", view: "plant", flow: "request" },
    say: "Inside homie, 25 machines work in 12 departments.",
    more: "A machine here is one class or file of homie's code. This request passes the ones on the blue route.",
  },
  {
    at: { layer: "inside", view: "line", step: "door" },
    say: "The front door checks the key.",
    more: "The key says: this home, the bathroom patch. A wrong key gets no further.",
  },
  {
    at: { layer: "inside", view: "line", step: "shelf" },
    say: "The registry lists the skills that are switched on.",
    more: "Here it is one: household lists. Its phrases are written in its own file.",
  },
  {
    at: { layer: "inside", view: "line", step: "words" },
    say: "The planner finds a phrase that fits: “… is over”.",
    more: "It is a comparison of text. That is why “Shampoo is over” never goes to an AI model.",
  },
  {
    at: { layer: "inside", open: "x:planner" },
    say: "Every machine opens. This is the planner from the inside.",
    more: "Each part is a function. Press one to see what it does, and press it again for its code.",
  },
  {
    at: { layer: "inside", view: "line", step: "gate" },
    say: "The gate decides whether it is allowed.",
    more: "Adding to the home's own list is allowed. Sending something out would need a yes on a phone. Money is always refused.",
  },
  {
    at: { layer: "inside", view: "line", step: "note" },
    say: "The undo notes are written before anything changes.",
    more: "If the disk is full, homie stops here and changes nothing.",
  },
  {
    at: { layer: "inside", view: "line", step: "do" },
    say: "The runner checks the decision again, then acts.",
    more: "A decision is good for five seconds, once, and only for exactly this.",
  },
  {
    at: { layer: "inside", view: "line", step: "store" },
    say: "The store writes “Shampoo” into this home's own file.",
    more: "The real one is encrypted. In the recorded runs homie's practice store stands in for it.",
  },
  {
    at: { layer: "inside", view: "line", step: "sentence" },
    say: "The answer builder picks the skill's own sentence.",
    more: "“Added {entry} to the list.” becomes “Added Shampoo to the list.”",
  },
  {
    at: { layer: "inside", view: "line", step: "fit" },
    say: "Delivery fits the answer to the patch.",
    more: "The bathroom patch has no screen. So it gets a sentence to speak, and a light.",
  },
  {
    at: { layer: "touch", tp: "bathroom", fw: "show" },
    say: "The patch speaks, and its light turns green.",
    more: "Only the patch that asked gets the answer.",
  },
  {
    at: { layer: "real", sc: "add", t: 6.2 },
    say: "“Added Shampoo to the list.”",
    more: "That was one request, through all three layers.",
  },
];

export function seen() {
  let list = [];
  try {
    list = JSON.parse(localStorage.getItem(KEPT) ?? "[]");
  } catch {
    // Without a place to keep it, the map starts empty each time.
  }
  const all = new Set(list);
  return {
    has: (id) => all.has(id),
    add(id) {
      if (!id || all.has(id)) return;
      all.add(id);
      try {
        localStorage.setItem(KEPT, JSON.stringify([...all]));
      } catch {
        // Only a nicety.
      }
    },
  };
}

export function start(box, { follow, explore, scenarios, run, close }, over = false) {
  const way = (name, what, act, main) =>
    h(main ? "button.way.main" : "button.way", { type: "button", onclick: act }, h("b", name), h("span", what));
  box.replaceChildren(
    h(
      "div",
      h(
        "h2",
        { tabindex: "-1" },
        over ? "That was one request, from start to end" : "What happens when you talk to homie?",
      ),
      btn("Close", close, { class: "close" }),
      p(
        over
          ? "Where would you like to go next?"
          : "homie is a private helper for one home. You talk to a patch in a room, and a small computer in the same home does the work.",
      ),
      over
        ? way("See all machines", "25 machines in 12 departments. Press one to see what it does.", explore, true)
        : way(
            "Follow one request",
            `“Shampoo is over”, in ${TOUR.length} stops, from the hand to the code and back.`,
            follow,
            true,
          ),
      over
        ? way("See what can go wrong", "The same request, and 28 other routes it can take.", scenarios.routes)
        : way("Explore all machines", "25 machines in 12 departments. Press one to see what it does.", explore),
      way("Pick a scenario", "16 things that happen in a home, and whether they work today.", scenarios.pick),
      way("Run your homie", "Type a sentence, or check the code in your folder.", run),
    ),
  );
}

export function map(box, known, { go, close, here }) {
  const dot = (id, name) =>
    h(
      "button",
      {
        type: "button",
        class: `${known.has(id) ? "seen" : ""}${id === here ? " on" : ""}`,
        "data-go": id,
        "aria-label": `${noOf(id)} ${name}${known.has(id) ? ", seen" : ""}`,
        onclick: () => go(id),
      },
      noOf(id) || name,
    );
  const machines = W.plant.machines.map((one) => `x:${one.id}`);
  const row = (title, ids) => h("div.row", h("span", title), h("div", ...ids.map((id) => dot(id, get(id).name))));
  box.replaceChildren(
    h("h3", "What you have seen"),
    btn("Close", close, { class: "close" }),
    p(
      h(
        "small",
        `${machines.filter((id) => known.has(id)).length} of ${machines.length} machines. A filled number is one you have seen.`,
      ),
    ),
    row("Scenarios", get("L:real").inside),
    row("Touchpoints", get("L:touch").inside),
    ...W.plant.depts
      .filter((d) => machines.some((id) => get(id).dept === d.id))
      .map((d) =>
        row(
          h("span", h("b.no", noOf(`D:${d.id}`)), d.name),
          machines.filter((id) => get(id).dept === d.id),
        ),
      ),
  );
}
