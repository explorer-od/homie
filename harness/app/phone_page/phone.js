// Minimal phone pairing bootstrap client (006 T07); replaced by app/screens in T09.

(function initPhoneBootstrap() {
  let token = "";
  const status = document.getElementById("status");
  const code = document.getElementById("code");
  const pairBtn = document.getElementById("pair");
  if (!pairBtn || !code) return;
  pairBtn.addEventListener("click", async () => {
    const resp = await fetch("/pair", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        format: "homie.pair/1",
        code: String(code.value || "").trim(),
        label: "Phone",
        parts: ["screen"],
      }),
    });
    if (!resp.ok) {
      if (status) status.textContent = "Pairing failed.";
      return;
    }
    const data = await resp.json();
    token = String(data.token || "");
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws`, ["homie.v1", `homie.token.${token}`]);
    ws.addEventListener("open", () => {
      if (status) status.textContent = "Connected.";
      ws.send(JSON.stringify({ format: "homie.hello/1", working_parts: ["screen"] }));
    });
  });
})();
