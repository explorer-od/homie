// Runs the homie of this checkout from the built page, as a person would: a typed request, then the whole check.
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const PORT = 8799;
process.env.SERVED = `http://127.0.0.1:${PORT}/`;
const server = spawn(fileURLToPath(new URL("../open", import.meta.url)), ["--port", String(PORT)]);
await new Promise((ready, never) => {
  let said = "";
  server.stdout.on("data", (text) => (said += text).includes("Open http") && ready());
  server.stderr.on("data", (text) => (said += text));
  server.on("exit", () => never(new Error(said)));
});
let left = 1;
try {
  const { $, click, errors, page, run, wait } = await import("./page.mjs");
  const box = $("bench");
  const until = async (what, seconds = 60) => {
    for (let tries = 0; tries < seconds * 20; tries++) {
      if (what()) return;
      await wait(50);
    }
    throw new Error(`nothing happened: ${what} ${box.textContent.slice(0, 400)}`);
  };
  const press = (name) => {
    const found = [...box.querySelectorAll("button")].find((one) => one.textContent.startsWith(name));
    assert.ok(found, `no button ${name}`);
    click(found);
  };
  run(1);
  click($("t-bench"));
  assert.equal(box.hidden, false);
  press("Tea is over");
  await until(() => box.querySelector(".talk"));
  assert.match(box.textContent, /Added Tea to the list/);
  assert.match(box.textContent, /On the shopping list now: Tea/);
  press("undo");
  await until(() => /Undone/.test(box.textContent));
  assert.match(box.textContent, /On the shopping list now: nothing/);
  press("Follow the last one");
  assert.equal(box.hidden, true);
  assert.equal(page.S.run, "typed");
  const steps = [];
  for (page.S.i = 0, page.sync(); ;) {
    steps.push($("say").textContent);
    if (page.S.i >= +$("track").max) break;
    click($("next"));
    run(3);
  }
  assert.ok(steps.length > 9, steps.join("\n"));
  click($("t-bench"));
  press("Check this checkout");
  click([...box.querySelectorAll("button.main")].find((one) => one.textContent === "Check this checkout"));
  await until(() => box.querySelector("[data-run]"));
  const rows = box.querySelectorAll("[data-run]").length;
  assert.ok(rows > 90, `${rows} runs`);
  assert.doesNotMatch(box.textContent, /undefined|NaN|\[object/);
  const gap = box.querySelector('[data-go^="g:"]');
  click(gap);
  assert.equal(page.S.open.at(-1), gap.dataset.go);
  assert.deepEqual(errors, []);
  console.log(`typed two sentences, followed ${steps.length} steps, saw ${rows} runs checked, no problems`);
  left = 0;
} catch (error) {
  console.error(error);
} finally {
  server.removeAllListeners("exit");
  server.kill();
}
process.exit(left);
