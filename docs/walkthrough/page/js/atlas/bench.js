// The bench: say something to the homie in this folder, and check all of it against what is expected.
import { h, p, btn } from "../dom.js";
import { ABOUT, ask } from "../data.js";
import { nodeFor, get } from "./nodes.js";

const HEAR = { en: "English", mr: "Marathi", hi: "Hindi" };
const EXAMPLES = [
  ["Tea is over", "en"],
  ["show list", "en"],
  ["undo", "en"],
  ["Tea is over?", "en"],
  ["साखर संपली", "mr"],
  ["चाय खत्म हो गई", "hi"],
];
const STATE = {
  passed: ["Passed", "ok", "Does what is expected."],
  failed: ["Failed", "bad", "Breaks what a spec or a skill file says, or stops with an error."],
  changed: ["Changed", "part", "Differs from the recording. That can be right: look at it."],
  fixed: ["Fault gone", "part", "A known fault no longer shows. Look whether it is really repaired."],
  "known fault": ["Known fault", "part", "Goes wrong as it did before."],
};
const said = [];
let last = null;
let report = null;
let only = null;
let busy = "";
let trouble = "";
let at = "kitchen";
let state = "good";

const choose = (label, value, options, change) =>
  h(
    "label",
    h("span", label),
    h(
      "select",
      { onchange: (event) => change(event.target.value) },
      ...options.map(([id, name]) => h("option", { value: id, selected: id === value }, name)),
    ),
  );
const lines = (values) =>
  values?.length ? h("ul.plain", ...values.map((one) => h("li", one))) : p(h("small", "Nothing"));

// One answer as a person gets it.
export function answered(result) {
  if (result.http >= 400) return `Refused at the door: ${result.http}, ${result.body.error.replaceAll("_", " ")}`;
  const one = result.sent?.at(-1);
  if (!one) return "No answer came.";
  const words = [
    one.spoken && `“${one.spoken}”`,
    one.shown && one.shown !== one.spoken && `on the screen “${one.shown}”`,
  ];
  return [...words, one.lines?.length && one.lines.join(", ")].filter(Boolean).join(", ") || "Only a light";
}

const compared = (row) => {
  const say = (one) =>
    Object.entries(one)
      .filter(([, value]) => value !== "" && value !== false && !(Array.isArray(value) && !value.length))
      .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(", ") : value}`)
      .join(" · ");
  const cell = (side, name) => {
    if (!side) return "It didn't run.";
    if (side.broken) return side.broken;
    if (name === "answers") return lines(side.answers.map(say));
    return name === "steps" ? `${side.steps} calls` : lines(side[name]);
  };
  const names = [
    ["answers", "Answers"],
    ["stored", "On the list"],
    ["noted", "Also saved"],
    ["steps", "Inner steps"],
  ];
  return h(
    "table",
    h("thead", h("tr", h("th", ""), h("th", "Expected"), h("th", "This checkout"))),
    h(
      "tbody",
      ...names.map(([name, title]) =>
        h("tr", h("th", title), h("td", cell(row.expected, name)), h("td", cell(row.actual, name))),
      ),
    ),
  );
};

export function bench(box, { open, follow, close, homes, places }) {
  const redraw = (tab) => show(tab);

  async function run(text, language) {
    if (busy || !text.trim()) return;
    busy = "Your homie is running.";
    trouble = "";
    redraw("try");
    try {
      const all = [...said, { at, text, language }];
      const found = await ask("run", { said: all, home: state });
      if (state === "good") said.push({ at, text, language });
      last = found;
    } catch (error) {
      trouble = error.message;
    }
    busy = "";
    redraw("try");
  }

  function trying() {
    const words = h("input", {
      type: "text",
      maxlength: "1000",
      "aria-label": "What you say",
      placeholder: "Tea is over",
    });
    let language = "en";
    const heard = last ? last.heard : [];
    const spoken = last ? [...said, ...(state === "good" ? [] : [{ at: last.input.at, text: last.title }])] : [];
    return [
      p(
        "Say something at a patch. The homie in this folder answers, with its files as they are now. ",
        "Each time it starts with an empty home and hears the whole conversation again.",
      ),
      h(
        "form",
        {
          onsubmit: (event) => {
            event.preventDefault();
            run(words.value, language);
          },
        },
        choose("At", at, Object.entries(places), (value) => (at = value)),
        h("label.wide", h("span", "You say"), words),
        choose("Language", language, Object.entries(HEAR), (value) => (language = value)),
        choose("In this home", state, Object.entries(homes), (value) => (state = value)),
        h("button.main", { type: "submit", disabled: !!busy }, "Run it"),
      ),
      h("div.pills", ...EXAMPLES.map(([text, of]) => btn(text, () => run(text, of), { disabled: !!busy }))),
      busy ? h("p.busy", { role: "status" }, busy) : "",
      trouble ? h("p.bad", { role: "alert" }, trouble) : "",
      last && last.code !== ABOUT.code
        ? h(
            "p.ask",
            "homie's files changed after this page was built. This answer comes from the changed files, and the pictures still show the old ones. Stop the walkthrough and start it again to see both.",
          )
        : "",
      last
        ? h(
            "div",
            { "aria-live": "polite" },
            h(
              "ol.talk",
              ...heard.map((one, number) =>
                h(
                  "li",
                  h("p", h("b", `${places[spoken[number]?.at] ?? "A patch"}: `), `“${spoken[number]?.text ?? ""}”`),
                  h("p", "homie: ", answered(one)),
                ),
              ),
            ),
            last.note ? p(h("small", last.note)) : "",
            p("On the shopping list now: ", last.list.length ? last.list.join(", ") : "nothing", "."),
            h(
              "div.pills",
              h("button.main", { type: "button", onclick: () => follow(last) }, "Follow the last one through homie"),
              btn("Start again with an empty home", () => {
                said.length = 0;
                last = null;
                redraw("try");
              }),
            ),
          )
        : "",
    ];
  }

  async function check() {
    busy = "All runs are being played on the homie in this folder.";
    trouble = "";
    redraw("check");
    try {
      report = await ask("check", {});
      only = null;
    } catch (error) {
      trouble = error.message;
    }
    busy = "";
    redraw("check");
  }

  function row(one) {
    const [name, tone] = STATE[one.state];
    const node = one.at && nodeFor(one.at.file, one.at.fn);
    return h(
      "details.run",
      { "data-run": `${one.group}/${one.id}` },
      h("summary", h(`span.tag.${tone}`, name), h("span", one.title)),
      one.why ? p(one.why) : "",
      one.at
        ? p(
            one.at.raised ? `An error came first. ${one.at.raised}. ` : "",
            `First difference: inner step ${one.step + 1}, `,
            node && get(node)
              ? btn(one.at.fn, () => open(node), { class: "link", "data-go": node })
              : h("code", one.at.fn),
            ` in ${one.at.file}.`,
          )
        : "",
      compared(one),
      one.stated.length
        ? h(
            "div",
            h("h4", "What homie's own files say"),
            h(
              "ul.plain",
              ...one.stated.map((promise) =>
                h(
                  "li",
                  `${promise.says}. `,
                  h(
                    "small",
                    `${promise.file}, line ${promise.line}${promise.stale ? ". That text is no longer there" : ""}`,
                  ),
                  promise.gap && get(`g:${promise.gap}`)
                    ? btn("See this gap", () => open(`g:${promise.gap}`), {
                        class: "link",
                        "data-go": `g:${promise.gap}`,
                      })
                    : "",
                ),
              ),
            ),
          )
        : "",
      p(
        h(
          "small",
          `${one.stated.length ? "Everything else is" : "Expected here is"} what commit ${report.expected.commit.slice(0, 7)} did when it was recorded on ${report.expected.day}.`,
        ),
      ),
    );
  }

  function checking() {
    const shown = report?.rows.filter((one) => !only || one.state === only) ?? [];
    return [
      p(
        "This plays every recorded run on the homie in this folder, with its files as they are now. ",
        "It compares the answers, the list, what is saved and each inner step.",
      ),
      h(
        "div.pills",
        h(
          "button.main",
          { type: "button", disabled: !!busy, onclick: check },
          report ? "Check again" : "Check this checkout",
        ),
      ),
      busy ? h("p.busy", { role: "status" }, busy) : "",
      trouble ? h("p.bad", { role: "alert" }, trouble) : "",
      report
        ? h(
            "div",
            h(
              "p",
              { role: "status" },
              `${report.rows.length} runs on ${report.branch} at ${report.commit.slice(0, 7)}, `,
              report.changed.length
                ? `with ${report.changed.length} changed file${report.changed.length === 1 ? "" : "s"}.`
                : "with no changed files.",
            ),
            h(
              "div.pills",
              { role: "group", "aria-label": "Show only" },
              ...Object.entries(STATE)
                .filter(([id]) => report.count[id])
                .map(([id, [name, tone, what]]) =>
                  btn(
                    `${report.count[id]} ${name.toLowerCase()}`,
                    () => {
                      only = only === id ? null : id;
                      redraw("check");
                    },
                    { "aria-pressed": String(only === id), class: tone, title: what },
                  ),
                ),
            ),
            ...Object.entries(report.groups).map(([group, name]) => {
              const own = shown.filter((one) => one.group === group);
              const first = own.toSorted((a, b) => (a.state === "passed") - (b.state === "passed"));
              return own.length ? h("section", h("h3", name), ...first.map(row)) : "";
            }),
          )
        : "",
      h(
        "details",
        h("summary", "What stands in for the real thing here"),
        h(
          "ul.plain",
          ...[
            "A store in memory, homie's own practice store, in place of the encrypted database.",
            "Direct calls in place of the web server and its open line.",
            "A written script in place of an AI model. No model is asked.",
            "homie's own pretend shop in place of tool servers.",
            "Typed words in place of a patch and its microphone.",
          ].map((one) => h("li", one)),
        ),
        p("The real server with its encrypted database runs in Docker: ", h("code", "tests/standins/local.sh"), "."),
      ),
      p(h("small", "The same check in a terminal: "), h("code", "docs/walkthrough/open check")),
    ];
  }

  function show(tab) {
    const typed = box.querySelector("input")?.value ?? "";
    const tabs = [
      ["try", "Try a sentence"],
      ["check", "Check this checkout"],
    ];
    box.replaceChildren(
      h(
        "div",
        h("h2", { tabindex: "-1" }, "Run the homie in this folder"),
        btn("Close", close, { class: "close" }),
        h(
          "div.group",
          { role: "group", "aria-label": "What to run" },
          ...tabs.map(([id, name]) => btn(name, () => redraw(id), { "aria-pressed": String(tab === id) })),
        ),
        ...(tab === "try" ? trying() : checking()).filter(Boolean),
      ),
    );
    if (busy && typed) box.querySelector("input").value = typed;
    box.querySelector(tab === "try" && !busy ? "input" : "h2")?.focus({ preventScroll: true });
  }
  return show;
}
