// Phone Lists screen controller: textContent only, generation-guarded (018 T03, R3).

(function initHomieLists(globalScope) {
  function createListsPanel({ client, t }) {
    let collections = null;
    let activeCollection = "";
    let loading = false;
    let errorKey = "";
    let statusKey = "";
    let pendingAction = null;
    let generation = 0;

    const headingEl = () => document.getElementById("lists-heading");
    const selectEl = () => document.getElementById("lists-collection-select");
    const addInputEl = () => document.getElementById("list-add-input");
    const addBtnEl = () => document.getElementById("list-add-btn");
    const clearBtnEl = () => document.getElementById("list-clear-btn");
    const clearConfirmEl = () => document.getElementById("list-clear-confirm-btn");
    const statusEl = () => document.getElementById("lists-status");
    const itemsEl = () => document.getElementById("lists-items");

    function applyLabels() {
      const h = headingEl();
      if (h) h.textContent = t("lists_heading");
      const inp = addInputEl();
      if (inp) {
        inp.placeholder = t("list_add_placeholder");
        inp.setAttribute("aria-label", t("list_add_placeholder"));
      }
      const addBtn = addBtnEl();
      if (addBtn) addBtn.textContent = t("list_add_btn");
      const clearBtn = clearBtnEl();
      if (clearBtn) clearBtn.textContent = t("list_clear_btn");
      const confirmBtn = clearConfirmEl();
      if (confirmBtn) confirmBtn.textContent = `${t("list_clear_confirm")} (${t("cannot_undo")})`;
    }

    function pickCollection() {
      const names = collections ? Object.keys(collections).sort() : [];
      if (names.length === 0) {
        activeCollection = "";
        return names;
      }
      if (!activeCollection || !Object.prototype.hasOwnProperty.call(collections, activeCollection)) {
        activeCollection = names[0];
      }
      return names;
    }

    function renderConfirmBanner(ul) {
      if (!pendingAction) return;
      const box = document.createElement("li");
      box.setAttribute("data-role", "confirm-banner");
      const warn = document.createElement("p");
      warn.textContent = `${pendingAction.summary} — ${t("cannot_undo")}`;
      const okBtn = document.createElement("button");
      okBtn.type = "button";
      okBtn.textContent = t("list_confirm_btn");
      okBtn.setAttribute("data-action", "confirm-mutation");
      okBtn.addEventListener("click", () => {
        const next = pendingAction;
        pendingAction = null;
        if (next) void runMutation(next.payload);
      });
      const cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.textContent = t("no");
      cancelBtn.setAttribute("data-action", "cancel-mutation");
      cancelBtn.addEventListener("click", () => {
        pendingAction = null;
        render();
      });
      box.append(warn, okBtn, cancelBtn);
      ul.appendChild(box);
    }

    function render() {
      applyLabels();
      const ul = itemsEl();
      const st = statusEl();
      const sel = selectEl();
      const confirmBtn = clearConfirmEl();
      if (st) st.textContent = statusKey ? t(statusKey) : "";
      if (confirmBtn) confirmBtn.hidden = !(pendingAction && pendingAction.kind === "clear");
      if (!ul) return;
      ul.replaceChildren();
      if (loading) {
        const li = document.createElement("li");
        li.textContent = t("loading");
        ul.appendChild(li);
        return;
      }
      if (errorKey) {
        const li = document.createElement("li");
        li.textContent = t(errorKey);
        ul.appendChild(li);
        return;
      }
      if (!collections) {
        if (sel) {
          sel.replaceChildren();
          sel.hidden = true;
        }
        return;
      }
      const names = pickCollection();
      if (sel) {
        sel.replaceChildren();
        for (const name of names) {
          const opt = document.createElement("option");
          opt.value = name;
          opt.textContent = name;
          sel.appendChild(opt);
        }
        sel.value = activeCollection;
        sel.hidden = names.length <= 1;
      }
      renderConfirmBanner(ul);
      const entries = activeCollection ? collections[activeCollection] || [] : [];
      if (entries.length === 0) {
        const li = document.createElement("li");
        li.textContent = t("list_empty");
        ul.appendChild(li);
        return;
      }
      for (const entry of entries) {
        const li = document.createElement("li");
        const span = document.createElement("span");
        span.textContent = String(entry.value || "");
        const editIn = document.createElement("input");
        editIn.type = "text";
        editIn.value = String(entry.value || "");
        editIn.setAttribute("data-role", "edit");
        editIn.setAttribute("aria-label", `${t("list_edit_btn")}: ${entry.value}`);
        const saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.textContent = t("list_save_btn");
        saveBtn.setAttribute("data-action", "save");
        saveBtn.addEventListener("click", () => {
          const nextVal = String(editIn.value || "").trim();
          if (nextVal && nextVal !== entry.value) {
            pendingAction = {
              kind: "edit",
              summary: `${t("list_save_btn")}: ${entry.value} → ${nextVal}`,
              payload: {
                action: "edit",
                entry_id: entry.entry_id,
                value: nextVal,
                expected_revision: entry.revision,
              },
            };
            render();
          }
        });
        const remBtn = document.createElement("button");
        remBtn.type = "button";
        remBtn.textContent = t("list_remove_btn");
        remBtn.setAttribute("data-action", "remove");
        remBtn.addEventListener("click", () => {
          pendingAction = {
            kind: "remove",
            summary: `${t("list_remove_btn")}: ${entry.value}`,
            payload: {
              action: "remove",
              entry_id: entry.entry_id,
              expected_revision: entry.revision,
            },
          };
          render();
        });
        li.append(span, editIn, saveBtn, remBtn);
        ul.appendChild(li);
      }
    }

    async function load() {
      if (typeof client.fetchLists !== "function") return;
      generation += 1;
      const gen = generation;
      loading = true;
      errorKey = "";
      pendingAction = null;
      render();
      const res = await client.fetchLists();
      if (gen !== generation) return;
      loading = false;
      if (res.ok && res.data && res.data.collections) {
        collections = res.data.collections;
      } else {
        collections = null;
        errorKey = res.status === 0 ? "offline" : "error";
      }
      render();
    }

    async function runMutation(payload) {
      if (!activeCollection || typeof client.mutateList !== "function") return;
      const gen = generation;
      statusKey = "";
      pendingAction = null;
      const res = await client.mutateList(activeCollection, payload);
      if (gen !== generation) return;
      if (res.data && res.data.collections) {
        collections = res.data.collections;
      }
      if (res.status === 409) {
        statusKey = "list_conflict";
      } else if (!res.ok) {
        statusKey = res.status === 0 ? "offline" : "error";
      }
      render();
    }

    function bind() {
      const sel = selectEl();
      if (sel) {
        sel.addEventListener("change", () => {
          activeCollection = sel.value;
          pendingAction = null;
          render();
        });
      }
      const addBtn = addBtnEl();
      if (addBtn) {
        addBtn.addEventListener("click", () => {
          const inp = addInputEl();
          const val = inp ? String(inp.value || "").trim() : "";
          if (!val) return;
          if (inp) inp.value = "";
          void runMutation({ action: "add", value: val });
        });
      }
      const clearBtn = clearBtnEl();
      if (clearBtn) {
        clearBtn.addEventListener("click", () => {
          if (!activeCollection) return;
          pendingAction = pendingAction && pendingAction.kind === "clear"
            ? null
            : {
                kind: "clear",
                summary: `${t("list_clear_btn")}: ${activeCollection}`,
                payload: { action: "clear", confirm: true },
              };
          render();
        });
      }
      const confirmBtn = clearConfirmEl();
      if (confirmBtn) {
        confirmBtn.addEventListener("click", () => {
          if (!pendingAction || pendingAction.kind !== "clear") return;
          const next = pendingAction;
          pendingAction = null;
          void runMutation(next.payload);
        });
      }
      render();
    }

    function clear() {
      generation += 1;
      collections = null;
      activeCollection = "";
      loading = false;
      errorKey = "";
      statusKey = "";
      pendingAction = null;
      const inp = addInputEl();
      if (inp) inp.value = "";
      const sel = selectEl();
      if (sel) {
        sel.replaceChildren();
        sel.hidden = true;
      }
      render();
    }

    return { bind, load, render, clear };
  }

  globalScope.HomieLists = { createListsPanel };
})(window);
