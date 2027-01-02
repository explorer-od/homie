// Admin Family & Patches screen renderer: textContent only, generation-guarded (018 R4).

(function initHomieMembers(globalScope) {
  function clearChildren(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function createMembersPanel({ client, t, onAdminChange }) {
    let members = [];
    let patches = [];
    let allowed = false;
    let lastCode = "";
    let statusKey = "";
    let generation = 0;

    function render() {
      const sec = document.getElementById("members-section");
      const heading = document.getElementById("members-heading");
      const nameInput = document.getElementById("member-name-input");
      const codeBtn = document.getElementById("member-code-btn");
      const codeOut = document.getElementById("member-code-output");
      const statusEl = document.getElementById("members-status");
      const membersList = document.getElementById("members-list");
      const patchesList = document.getElementById("patches-list");
      if (heading) heading.textContent = t("members_heading");
      if (nameInput) nameInput.placeholder = t("member_name_placeholder");
      if (codeBtn) codeBtn.textContent = t("member_code_btn");
      if (sec) sec.hidden = !allowed;
      if (typeof onAdminChange === "function") onAdminChange(allowed);
      if (codeOut) codeOut.textContent = lastCode ? `${t("member_code_label")}: ${lastCode}` : "";
      if (statusEl) statusEl.textContent = statusKey ? t(statusKey) : "";
      if (!allowed) {
        if (membersList) clearChildren(membersList);
        if (patchesList) clearChildren(patchesList);
        return;
      }
      if (membersList) {
        clearChildren(membersList);
        for (const name of members) {
          const li = document.createElement("li");
          li.textContent = String(name);
          membersList.appendChild(li);
        }
      }
      if (!patchesList) return;
      clearChildren(patchesList);
      if (patches.length === 0) {
        const empty = document.createElement("p");
        empty.textContent = t("patches_empty");
        patchesList.appendChild(empty);
        return;
      }
      for (const patch of patches) {
        const card = document.createElement("article");
        card.className = "card";
        card.setAttribute("data-patch-id", String(patch.patch_id));
        const title = document.createElement("h3");
        title.textContent = String(patch.label || patch.patch_id);
        const mode = document.createElement("p");
        const people = Array.isArray(patch.people) ? patch.people : [];
        if (patch.personal && people.length === 1) {
          mode.textContent = `${t("patch_personal_prefix")}: ${String(people[0])}`;
        } else if (patch.personal) {
          mode.textContent = t("patch_personal_unassigned");
        } else {
          mode.textContent = t("patch_shared");
        }
        const sel = document.createElement("select");
        sel.setAttribute("aria-label", `${t("patch_assign_label")}: ${title.textContent}`);
        for (const name of members) {
          const opt = document.createElement("option");
          opt.value = String(name);
          opt.textContent = String(name);
          if (patch.personal && people[0] === name) opt.selected = true;
          sel.appendChild(opt);
        }
        const assignBtn = document.createElement("button");
        assignBtn.type = "button";
        assignBtn.textContent = t("patch_assign_btn");
        assignBtn.disabled = members.length === 0;
        assignBtn.addEventListener("click", async () => {
          const owner = String(sel.value || "");
          if (!owner || typeof client.setPatchOwnership !== "function") return;
          const gen = generation;
          const res = await client.setPatchOwnership(patch.patch_id, true, [owner]);
          if (gen !== generation) return;
          if (res.ok && res.data) {
            members = Array.isArray(res.data.members) ? res.data.members : members;
            patches = Array.isArray(res.data.patches) ? res.data.patches : patches;
            statusKey = "";
          } else {
            statusKey = "error";
          }
          render();
        });
        const sharedBtn = document.createElement("button");
        sharedBtn.type = "button";
        sharedBtn.textContent = t("patch_shared_btn");
        sharedBtn.addEventListener("click", async () => {
          if (typeof client.setPatchOwnership !== "function") return;
          const gen = generation;
          const res = await client.setPatchOwnership(patch.patch_id, false, []);
          if (gen !== generation) return;
          if (res.ok && res.data) {
            members = Array.isArray(res.data.members) ? res.data.members : members;
            patches = Array.isArray(res.data.patches) ? res.data.patches : patches;
            statusKey = "";
          } else {
            statusKey = "error";
          }
          render();
        });
        card.append(title, mode, sel, assignBtn, sharedBtn);
        patchesList.appendChild(card);
      }
    }

    async function load() {
      if (typeof client.fetchPatches !== "function") return;
      const gen = generation;
      const res = await client.fetchPatches();
      if (gen !== generation) return;
      if (res.ok && res.data) {
        allowed = true;
        members = Array.isArray(res.data.members) ? res.data.members : [];
        patches = Array.isArray(res.data.patches) ? res.data.patches : [];
        statusKey = "";
      } else {
        allowed = false;
        members = [];
        patches = [];
      }
      render();
    }

    function clear() {
      generation += 1;
      allowed = false;
      members = [];
      patches = [];
      lastCode = "";
      statusKey = "";
      const nameInput = document.getElementById("member-name-input");
      if (nameInput) nameInput.value = "";
      render();
    }

    function bind() {
      const codeBtn = document.getElementById("member-code-btn");
      const nameInput = document.getElementById("member-name-input");
      if (codeBtn && nameInput) {
        codeBtn.addEventListener("click", async () => {
          const name = String(nameInput.value || "").trim();
          if (!name || typeof client.createMemberCode !== "function") return;
          const gen = generation;
          const res = await client.createMemberCode(name);
          if (gen !== generation) return;
          if (res.ok && res.data && res.data.code) {
            lastCode = String(res.data.code);
            nameInput.value = "";
            statusKey = "";
          } else {
            lastCode = "";
            statusKey = "error";
          }
          render();
        });
      }
      render();
    }

    return { bind, load, render, clear };
  }

  globalScope.HomieMembers = { createMembersPanel };
})(window);
