// Phone Money & Activity screen controller (007 T05, R1/R2/R3, SCR-1/SCR-2).

(function initHomieActivity(globalScope) {
  function fmtRupees(val) {
    const num = Number(val || 0);
    return `₹${num.toFixed(2)}`;
  }

  function createActivityPanel({ client, t }) {
    let snapshot = null;
    let loading = false;
    let errorKey = "";
    let statusKey = "";
    let generation = 0;

    const headingEl = () => document.getElementById("activity-heading");
    const summaryEl = () => document.getElementById("activity-summary");
    const listEl = () => document.getElementById("activity-list");
    const dailyIn = () => document.getElementById("limit-daily-input");
    const totalIn = () => document.getElementById("limit-total-input");
    const saveBtn = () => document.getElementById("limit-save-btn");
    const topupBtn = () => document.getElementById("limit-topup-btn");
    const statusEl = () => document.getElementById("limits-status");

    function applyLabels() {
      const h = headingEl();
      if (h) h.textContent = t("activity_heading");
      const d = dailyIn();
      if (d) {
        d.placeholder = t("daily_limit_label");
        d.setAttribute("aria-label", t("daily_limit_label"));
      }
      const tot = totalIn();
      if (tot) {
        tot.placeholder = t("total_limit_label");
        tot.setAttribute("aria-label", t("total_limit_label"));
      }
      const sb = saveBtn();
      if (sb) sb.textContent = t("save_limits");
      const tb = topupBtn();
      if (tb) tb.textContent = t("topup_20");
    }

    function render() {
      applyLabels();
      const sum = summaryEl();
      const ul = listEl();
      const st = statusEl();
      if (st) st.textContent = statusKey ? t(statusKey) : "";
      if (!sum || !ul) return;
      ul.replaceChildren();
      if (loading) {
        sum.textContent = t("loading");
        return;
      }
      if (errorKey) {
        sum.textContent = t(errorKey);
        return;
      }
      if (!snapshot) {
        sum.textContent = t("offline");
        return;
      }
      const effectiveDaily = Number(snapshot.daily_limit_inr || 0) + Number(snapshot.topup_today_inr || 0);
      const totalVal = Number(snapshot.total_limit_inr || 0);
      const totalPart = totalVal > 0 ? `${t("total_limit_label")}: ${fmtRupees(totalVal)}` : `${t("total_limit_label")}: ${t("limit_none")}`;
      const capPart = snapshot.limit_reached ? ` — ${t("limit_reached")}` : "";
      sum.textContent = `${t("spent_today_label")}: ${fmtRupees(snapshot.spent_today_inr)} / ${t("daily_limit_label")}: ${fmtRupees(effectiveDaily)} (${totalPart})${capPart}`;

      const entries = Array.isArray(snapshot.entries) ? snapshot.entries : [];
      if (entries.length === 0) {
        const li = document.createElement("li");
        li.textContent = t("activity_empty");
        ul.appendChild(li);
        return;
      }
      for (const entry of entries) {
        const li = document.createElement("li");
        const dest = entry.receiver ? ` → ${String(entry.receiver)}` : "";
        const est = entry.estimated ? ` (${t("estimated_badge")})` : "";
        const words = entry.words ? ` — ${entry.words}` : "";
        li.textContent = `${entry.summary}${dest}: ${fmtRupees(entry.cost_inr)}${est}${words}`;
        ul.appendChild(li);
      }
    }

    async function load() {
      if (typeof client.fetchActivity !== "function") return;
      generation += 1;
      const gen = generation;
      loading = true;
      errorKey = "";
      render();
      const res = await client.fetchActivity();
      if (gen !== generation) return;
      loading = false;
      if (res.ok && res.data) {
        snapshot = res.data;
        const d = dailyIn();
        const tot = totalIn();
        if (d) d.value = String(snapshot.daily_limit_inr ?? "");
        if (tot) tot.value = String(snapshot.total_limit_inr ?? "");
      } else {
        snapshot = null;
        errorKey = res.status === 0 ? "offline" : "error";
      }
      render();
    }

    async function submitLimits(payload) {
      if (!snapshot || typeof client.saveLimits !== "function") return;
      const gen = generation;
      statusKey = "";
      const res = await client.saveLimits(payload);
      if (gen !== generation) return;
      if (res.ok) {
        await load();
        return;
      }
      if (res.status === 403) {
        statusKey = "limits_readonly";
      } else if (res.status === 409) {
        statusKey = "limits_conflict";
        await load();
        return;
      } else {
        statusKey = "error";
      }
      render();
    }

    function bind() {
      const sb = saveBtn();
      if (sb) {
        sb.addEventListener("click", () => {
          if (!snapshot) return;
          const payload = { revision: Number(snapshot.revision || 0) };
          const rawDaily = dailyIn() ? String(dailyIn().value || "").trim() : "";
          const rawTotal = totalIn() ? String(totalIn().value || "").trim() : "";
          if (rawDaily !== "") payload.daily_limit_inr = Number(rawDaily);
          if (rawTotal !== "") payload.total_limit_inr = Number(rawTotal);
          void submitLimits(payload);
        });
      }
      const tb = topupBtn();
      if (tb) {
        tb.addEventListener("click", () => {
          if (!snapshot) return;
          const reqId = `topup-${Date.now()}-${Math.floor(Math.random() * 100000)}`;
          void submitLimits({
            revision: Number(snapshot.revision || 0),
            topup_today_inr: 20,
            request_id: reqId,
          });
        });
      }
      render();
    }

    function clear() {
      generation += 1;
      snapshot = null;
      loading = false;
      errorKey = "";
      statusKey = "";
      const d = dailyIn();
      const tot = totalIn();
      if (d) d.value = "";
      if (tot) tot.value = "";
      render();
    }

    return { bind, load, clear, render };
  }

  globalScope.HomieActivity = { createActivityPanel };
})(window);
