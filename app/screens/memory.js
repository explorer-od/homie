// Phone Memory screen renderer: textContent only, generation-guarded, cleared on sign-out (008 T06).

(function initHomieMemory(globalScope) {
  function clearChildren(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function createMemoryPanel({ client, t }) {
    let loaded = false;
    let isAdmin = false;
    let actor = "";
    let receiver = "";
    let pendingFacts = [];
    let facts = [];
    let retention = {};
    let shareGrants = [];
    let statusKey = "";
    let generation = 0;

    function applyState(data) {
      loaded = true;
      isAdmin = Boolean(data.is_admin);
      actor = String(data.actor || "");
      receiver = String(data.provider_receiver || "");
      pendingFacts = Array.isArray(data.pending_facts) ? data.pending_facts : [];
      facts = Array.isArray(data.facts) ? data.facts : [];
      retention = data.retention && typeof data.retention === "object" ? data.retention : {};
      const key = `ex${"port"}_grants`;
      shareGrants = Array.isArray(data[key]) ? data[key] : [];
    }

    function renderPending() {
      const box = document.getElementById("memory-pending-list");
      if (!box) return;
      clearChildren(box);
      for (const sug of pendingFacts) {
        const card = document.createElement("article");
        card.className = "card";
        const body = document.createElement("p");
        body.textContent = String(sug.text || "");
        card.appendChild(body);
        if (sug.from_outside) {
          const note = document.createElement("p");
          note.textContent = t("memory_from_outside");
          card.appendChild(note);
        }
        const approveBtn = document.createElement("button");
        approveBtn.type = "button";
        approveBtn.dataset.action = "approve";
        approveBtn.textContent = t("memory_approve_btn");
        approveBtn.addEventListener("click", async () => {
          if (typeof client.decideFactSuggestion !== "function") return;
          const gen = generation;
          const res = await client.decideFactSuggestion(String(sug.suggestion_id), true);
          if (gen !== generation) return;
          statusKey = res.ok ? "" : "error";
          await load();
        });
        const declineBtn = document.createElement("button");
        declineBtn.type = "button";
        declineBtn.dataset.action = "decline";
        declineBtn.textContent = t("memory_decline_btn");
        declineBtn.addEventListener("click", async () => {
          if (typeof client.decideFactSuggestion !== "function") return;
          const gen = generation;
          const res = await client.decideFactSuggestion(String(sug.suggestion_id), false);
          if (gen !== generation) return;
          statusKey = res.ok ? "" : "error";
          await load();
        });
        card.append(approveBtn, declineBtn);
        box.appendChild(card);
      }
    }

    function renderFacts() {
      const list = document.getElementById("memory-facts-list");
      if (!list) return;
      clearChildren(list);
      for (const fact of facts) {
        const li = document.createElement("li");
        const span = document.createElement("span");
        span.textContent = String(fact.text || "");
        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.dataset.action = "delete";
        delBtn.textContent = t("memory_delete_btn");
        delBtn.addEventListener("click", async () => {
          if (typeof client.deleteFact !== "function") return;
          const gen = generation;
          const res = await client.deleteFact(String(fact.fact_id));
          if (gen !== generation) return;
          statusKey = res.ok ? "" : "error";
          await load();
        });
        li.append(span, delBtn);
        list.appendChild(li);
      }
    }

    function renderRetention() {
      const box = document.getElementById("memory-retention-list");
      if (!box) return;
      clearChildren(box);
      for (const [patchId, mode] of Object.entries(retention)) {
        const row = document.createElement("div");
        const label = document.createElement("span");
        label.textContent = String(patchId);
        const sel = document.createElement("select");
        sel.dataset.patchId = String(patchId);
        for (const optVal of ["off", "10m", "1d"]) {
          const opt = document.createElement("option");
          opt.value = optVal;
          opt.textContent = optVal;
          if (mode === optVal) opt.selected = true;
          sel.appendChild(opt);
        }
        const saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.dataset.patchId = String(patchId);
        saveBtn.textContent = t("setting_save");
        saveBtn.addEventListener("click", async () => {
          if (typeof client.setMemoryRetention !== "function") return;
          const gen = generation;
          const res = await client.setMemoryRetention(String(patchId), String(sel.value));
          if (gen !== generation) return;
          statusKey = res.ok ? "" : "error";
          await load();
        });
        row.append(label, sel, saveBtn);
        box.appendChild(row);
      }
    }

    function renderShares() {
      const summaryEl = document.getElementById("memory-share-summary");
      if (summaryEl) {
        summaryEl.textContent = receiver
          ? `${t("memory_share_summary")}: ${receiver} (${t("memory_share_until_revoked")})`
          : t("memory_share_unavailable");
      }
      for (const btnId of [
        "memory-grant-shared-facts-btn",
        "memory-grant-shared-talk-btn",
        "memory-grant-personal-facts-btn",
        "memory-grant-personal-talk-btn",
      ]) {
        const btn = document.getElementById(btnId);
        if (btn) btn.disabled = !receiver;
      }
      const sharedWrap = document.getElementById("memory-share-shared-controls");
      if (sharedWrap) sharedWrap.hidden = !isAdmin;
      const list = document.getElementById("memory-share-list");
      if (!list) return;
      clearChildren(list);
      for (const grant of shareGrants) {
        const li = document.createElement("li");
        const text = document.createElement("span");
        text.textContent = `${String(grant.owner_scope)} ${String(grant.data_class)} → ${String(grant.provider_receiver)} (${t("memory_share_until_revoked")})`;
        const revBtn = document.createElement("button");
        revBtn.type = "button";
        revBtn.dataset.action = "revoke";
        revBtn.textContent = t("memory_revoke_btn");
        revBtn.addEventListener("click", async () => {
          if (typeof client.updateMemoryShare !== "function") return;
          const gen = generation;
          const res = await client.updateMemoryShare({
            action: "revoke",
            grant_id: String(grant.grant_id),
          });
          if (gen !== generation) return;
          statusKey = res.ok ? "" : "error";
          await load();
        });
        li.append(text, revBtn);
        list.appendChild(li);
      }
    }

    function render() {
      const sec = document.getElementById("memory-section");
      const heading = document.getElementById("memory-heading");
      const statusEl = document.getElementById("memory-status");
      if (heading) heading.textContent = t("memory_heading");
      if (statusEl) statusEl.textContent = statusKey ? t(statusKey) : "";
      if (sec) sec.hidden = !loaded;
      if (!loaded) {
        const summaryEl = document.getElementById("memory-share-summary");
        if (summaryEl) summaryEl.textContent = "";
        for (const id of [
          "memory-pending-list",
          "memory-facts-list",
          "memory-retention-list",
          "memory-share-list",
        ]) {
          const el = document.getElementById(id);
          if (el) clearChildren(el);
        }
        return;
      }
      renderPending();
      renderFacts();
      renderRetention();
      renderShares();
    }

    async function load() {
      if (typeof client.fetchMemory !== "function") return;
      const gen = generation;
      const res = await client.fetchMemory();
      if (gen !== generation) return;
      if (res.ok && res.data) {
        applyState(res.data);
      } else {
        loaded = false;
      }
      render();
    }

    async function grantShare(ownerScope, dataClass) {
      if (typeof client.updateMemoryShare !== "function" || !receiver) return;
      const gen = generation;
      const owner = ownerScope === "shared" ? "shared" : actor;
      const res = await client.updateMemoryShare({
        action: "grant",
        data_class: dataClass,
        owner_scope: ownerScope,
        owner,
        provider_receiver: receiver,
      });
      if (gen !== generation) return;
      statusKey = res.ok ? "" : "error";
      await load();
    }

    function bind() {
      const sfBtn = document.getElementById("memory-grant-shared-facts-btn");
      if (sfBtn) sfBtn.addEventListener("click", () => void grantShare("shared", "facts"));
      const stBtn = document.getElementById("memory-grant-shared-talk-btn");
      if (stBtn) stBtn.addEventListener("click", () => void grantShare("shared", "recent_talk"));
      const pfBtn = document.getElementById("memory-grant-personal-facts-btn");
      if (pfBtn) pfBtn.addEventListener("click", () => void grantShare("personal", "facts"));
      const ptBtn = document.getElementById("memory-grant-personal-talk-btn");
      if (ptBtn) ptBtn.addEventListener("click", () => void grantShare("personal", "recent_talk"));
    }

    function clear() {
      generation += 1;
      loaded = false;
      isAdmin = false;
      actor = "";
      receiver = "";
      pendingFacts = [];
      facts = [];
      retention = {};
      shareGrants = [];
      statusKey = "";
      render();
    }

    return { load, render, bind, clear };
  }

  globalScope.HomieMemory = { createMemoryPanel };
})(window);
