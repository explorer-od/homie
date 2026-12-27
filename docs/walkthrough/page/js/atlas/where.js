// The bar at the top: where you are on the left, and when on the right. Every level opens the things beside it.
import { h, btn } from "../dom.js";
import { get, noOf, insideOf } from "./nodes.js";

const LAYERS = ["L:real", "L:touch", "L:inside"];
const cut = (text, most) => (text.length > most ? `${text.slice(0, most - 1)}…` : text);
export const number = (id) => {
  const no = noOf(id);
  return no ? h("b.no", `${no} `) : "";
};
export const named = (id, most = 40) => [number(id), cut(get(id).name, most)];

// The things beside this one, in their order.
export function beside(ids, place) {
  const id = ids[place];
  if (place === 0) return LAYERS;
  const above = ids[place - 1];
  const all = above === "L:inside" ? insideOf("root").filter((x) => x.startsWith("D:")) : insideOf(above);
  const kind = get(id).kind;
  const same = all.filter((x) => get(x).kind === kind);
  return same.includes(id) ? same : all.includes(id) ? all : [id];
}

export function bar(box, menu, { go }) {
  const close = () => {
    menu.hidden = true;
    menu.of = null;
  };
  const unfold = (at, title, items) => {
    if (menu.of === at) return close();
    menu.of = at;
    menu.replaceChildren(
      h("h3", title),
      h(
        "ul",
        ...items.map(({ id, label, on, pick }) =>
          h(
            "li",
            h(
              "button",
              {
                type: "button",
                "data-go": id,
                "aria-current": on ? "true" : null,
                onclick: () => {
                  close();
                  pick();
                },
              },
              label,
            ),
          ),
        ),
      ),
    );
    menu.hidden = false;
    const place = at.getBoundingClientRect();
    menu.style.left = `${Math.max(8, Math.min(innerWidth - 380, place.left))}px`;
    menu.style.top = `${place.bottom + 4}px`;
    (menu.querySelector("[aria-current]") ?? menu.querySelector("button"))?.focus();
  };

  function level(ids, place) {
    const id = ids[place];
    const last = place === ids.length - 1;
    const all = beside(ids, place);
    const name = last
      ? h("span.here", { "aria-current": "page" }, ...named(id))
      : btn(named(id, 26), () => go(id), { "data-go": id });
    const more = h(
      "button.more",
      {
        type: "button",
        "aria-label": `What is beside ${get(id).name}`,
        "aria-haspopup": "true",
        disabled: all.length < 2,
        onclick: (event) =>
          unfold(
            event.currentTarget,
            place ? `In ${get(ids[place - 1]).name}` : "Layers",
            all.map((x) => ({ id: x, label: named(x, 46), on: x === id, pick: () => go(x) })),
          ),
      },
      "▾",
    );
    return h("li", name, more);
  }

  // ids: from the layer down to what is open. when: what is playing, and which step of it.
  function show(ids, when) {
    close();
    const long = ids.length > 5;
    const shown = ids
      .map((id, place) => ({ id, place }))
      .filter(({ place }) => !long || place < 2 || place > ids.length - 3);
    const folded = ids.slice(2, ids.length - 2);
    const levels = shown.map(({ place }) => level(ids, place));
    if (long)
      levels.splice(
        2,
        0,
        h(
          "li",
          btn(
            "…",
            (event) =>
              unfold(
                event.currentTarget,
                "In between",
                folded.map((id) => ({ id, label: named(id, 46), pick: () => go(id) })),
              ),
            { "aria-label": `${folded.length} levels in between` },
          ),
        ),
      );
    box.replaceChildren(
      h("ol", ...levels),
      when
        ? h(
            "button.when",
            {
              type: "button",
              disabled: !when.steps?.length,
              onclick: (event) => unfold(event.currentTarget, "Go to a step", when.steps),
            },
            h("span", cut(when.what, 34)),
            " ",
            h("b.step", when.step),
          )
        : "",
    );
  }
  return { show, close };
}
