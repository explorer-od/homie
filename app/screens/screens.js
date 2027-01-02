// Phone screens renderer: textContent only, with EN/HI/MR wording (PHN-1..3, SCR-1..3).

(function initHomieScreens(globalScope) {
  const STRINGS = globalScope.HomieStrings || { en: {} };
  const MAX_SESSION_SECONDS = 3600; // homie.preferences/1 session_seconds maximum
  const PAIR_REFUSED = {
    pair_failed_400: "code_refused",
    pair_failed_401: "code_refused",
    pair_failed_429: "code_wait",
  };
  const UNTIL_OPTIONS = [900, 3600, 14400];
  let lang = "en";
  let isOnline = false;
  let switching = false;
  const pending = new Map();
  const sending = new Set();
  const claimedApprovals = new Set();
  const privateAnswers = new Map();
  const selectedUntil = new Map();
  const grants = new Map();
  const stoppingGrants = new Set();
  let familyPrefs = null;
  let personalPrefs = null;
  let savingSettings = false;
  let isAdmin = false;
  let pairProblem = "offline";
  let closedNote = false;

  function t(key) {
    return (STRINGS[lang] || STRINGS.en)[key] || key;
  }

  function formatTitle(raw) {
    const clean = String(raw || "").trim();
    if (!clean) return "";
    return clean.replace(/\b[a-z0-9_]+(?:\.[a-z0-9_]+)+\b/gi, (m) =>
      m.split(".").pop().replace(/_/g, " ")
    );
  }

  function humanizeKey(key) {
    const clean = String(key || "").replace(/[_-]+/g, " ").trim();
    return clean ? clean[0].toUpperCase() + clean.slice(1) : "";
  }

  function formatScalar(val) {
    if (val === null || val === undefined) return "";
    if (Array.isArray(val)) {
      return val.map((item) => formatScalar(item)).filter(Boolean).join(", ");
    }
    if (typeof val === "object") {
      return Object.entries(val)
        .filter(([k]) => !k.startsWith("_") && !k.endsWith("_digest"))
        .map(([k, v]) => `${humanizeKey(k)}: ${formatScalar(v)}`)
        .join(", ");
    }
    return String(val);
  }

  function parseDetailObject(raw) {
    const text = String(raw || "").trim();
    if (!text.startsWith("{")) return null;
    try {
      const parsed = JSON.parse(text);
      return parsed && typeof parsed === "object" && !Array.isArray(parsed) ? parsed : null;
    } catch {
      return null;
    }
  }

  function matchesSchemaType(val, expectedType) {
    if (expectedType === "string") return typeof val === "string" && val.trim().length > 0;
    if (expectedType === "number") return typeof val === "number" && Number.isFinite(val);
    if (expectedType === "boolean") return typeof val === "boolean";
    if (expectedType === "array") return Array.isArray(val);
    if (expectedType === "object") {
      return val !== null && typeof val === "object" && !Array.isArray(val);
    }
    return false;
  }

  function formatDetails(raw) {
    const text = String(raw || "");
    const p = parseDetailObject(text);
    if (!p) return text;
    const parts = [];
    if (Array.isArray(p.display)) {
      for (const row of p.display) {
        if (row && typeof row === "object" && row.label && row.value !== undefined) {
          parts.push(`${String(row.label)}: ${formatScalar(row.value)}`);
        }
      }
    }
    const currency = typeof p.currency === "string" ? p.currency.trim() : "";
    const keys = Object.keys(p).sort();
    for (const k of keys) {
      if (
        k === "summary" || k === "display" || k === "required_fields" ||
        k.startsWith("_") || k.endsWith("_digest")
      ) {
        continue;
      }
      const v = p[k];
      if (v === "" || v === null || v === undefined) continue;
      const isMoney = currency && typeof v === "number" && /(?:^|_)(?:price|amount|cost|total)$/.test(k);
      parts.push(`${humanizeKey(k)}: ${isMoney ? `${currency} ${v}` : formatScalar(v)}`);
    }
    if (parts.length === 0 && typeof p.summary === "string" && p.summary.trim()) {
      parts.push(p.summary.trim());
    }
    return parts.length > 0 ? parts.join(" | ") : text;
  }

  function isApprovalComplete(approval) {
    if (!approval || !String(approval.title || "").trim()) return false;
    const formatted = formatDetails(approval.details);
    if (!String(formatted || "").trim()) return false;
    const schema = approval.presentation_schema;
    const hasSchema = schema !== undefined && schema !== null;
    const p = parseDetailObject(approval.details);
    if (hasSchema && !p) return false;
    if (p) {
      const envRecv = String(approval.receiver || "").trim();
      if (typeof p.receiver === "string" && p.receiver.trim()) {
        if (!envRecv || envRecv !== p.receiver.trim()) return false;
      }
      if (!schema || typeof schema !== "object" || Array.isArray(schema)) return false;
      const entries = Object.entries(schema);
      if (entries.length === 0) return false;
      for (const [reqKey, expectedType] of entries) {
        if (!String(reqKey || "").trim() || !matchesSchemaType(p[reqKey], expectedType)) {
          return false;
        }
      }
      if (Array.isArray(p.display)) {
        const byNorm = new Map();
        for (const [k, v] of Object.entries(p)) {
          if (
            k === "summary" || k === "display" || k === "required_fields" ||
            k.startsWith("_") || k.endsWith("_digest")
          ) {
            continue;
          }
          byNorm.set(k.toLowerCase(), formatScalar(v).trim());
          byNorm.set(humanizeKey(k).toLowerCase(), formatScalar(v).trim());
        }
        for (const row of p.display) {
          if (!row || typeof row !== "object" || !row.label) continue;
          const norm = String(row.label).trim().toLowerCase();
          if (byNorm.has(norm) && formatScalar(row.value).trim() !== byNorm.get(norm)) {
            return false;
          }
        }
      }
    }
    return true;
  }

  function formatGrantTitle(grant) {
    if (grant.title) return formatTitle(grant.title);
    const ability = formatTitle(grant.ability_id || grant.grant_id);
    if (grant.receiver && ability) return `${String(grant.receiver)}: ${ability}`;
    return ability || String(grant.receiver || grant.grant_id || "");
  }

  function formatEndsAt(endsAt) {
    const ts = Number(endsAt || 0);
    if (!ts || ts <= 0) return t("until_stopped");
    const target = new Date(ts * 1000);
    try {
      return new Intl.DateTimeFormat(lang, { dateStyle: "short", timeStyle: "short" }).format(target);
    } catch {
      return target.toISOString();
    }
  }

  function clearChildren(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function formatEpoch(epochSeconds) {
    const target = new Date(epochSeconds * 1000);
    try {
      return new Intl.DateTimeFormat(lang, { timeStyle: "short" }).format(target);
    } catch {
      return target.toISOString();
    }
  }

  function untilFromNow(secs) {
    return { secs, epoch: Math.floor(Date.now() / 1000) + secs };
  }

  function untilText({ secs, epoch }) {
    return `${t(`dur_${secs}`)} (${formatEpoch(epoch)})`;
  }

  function labelChoices(select, keys) {
    for (const choice of (select && select.options) || []) {
      if (keys[choice.value]) choice.textContent = t(keys[choice.value]);
    }
  }

  function applyStaticLabels() {
    const langLabel = document.getElementById("lang-label");
    const langSelect = document.getElementById("lang-select");
    const pairLabel = document.getElementById("pair-label");
    const pairCode = document.getElementById("pair-code");
    const pairBtn = document.getElementById("pair-btn");
    const approvals = document.getElementById("approvals-list");
    const grantsHeading = document.getElementById("grants-heading");
    const settingsHeading = document.getElementById("settings-heading");
    if (langLabel) langLabel.textContent = t("language");
    if (langSelect) langSelect.setAttribute("aria-label", t("language"));
    if (pairLabel) pairLabel.textContent = t("pair_code");
    if (pairCode) pairCode.setAttribute("aria-label", t("pair_code"));
    if (pairBtn) {
      pairBtn.textContent = t("pair_btn");
      pairBtn.setAttribute("aria-label", t("pair_aria"));
    }
    const signOutBtn = document.getElementById("sign-out-btn");
    if (signOutBtn) {
      signOutBtn.textContent = t("sign_out_btn");
      signOutBtn.setAttribute("aria-label", t("sign_out_btn"));
    }
    if (approvals) approvals.setAttribute("aria-label", t("waiting_aria"));
    const privateList = document.getElementById("private-answers-list");
    if (privateList) privateList.setAttribute("aria-label", t("private_answers_aria"));
    if (grantsHeading) grantsHeading.textContent = t("grants_heading");
    if (settingsHeading) settingsHeading.textContent = t("settings_heading");
    const scopeSel = document.getElementById("setting-scope");
    if (scopeSel) scopeSel.addEventListener("change", clearSettingInputs);
    const slotIn = document.getElementById("setting-slot");
    const refIn = document.getElementById("setting-ref");
    const saveBtn = document.getElementById("setting-save-btn");
    const resetPrefsBtn = document.getElementById("setting-reset-prefs-btn");
    const langIn = document.getElementById("setting-lang");
    const sessIn = document.getElementById("setting-session");
    if (scopeSel) scopeSel.setAttribute("aria-label", t("setting_scope"));
    labelChoices(scopeSel, { personal: "source_personal", family: "source_family" });
    if (langIn) langIn.setAttribute("aria-label", t("setting_lang"));
    labelChoices(langIn, { "": "setting_inherit" });
    if (sessIn) {
      sessIn.setAttribute("aria-label", t("setting_session"));
      sessIn.placeholder = t("setting_session");
    }
    const emergencyIn = document.getElementById("setting-emergency");
    if (emergencyIn) {
      emergencyIn.setAttribute("aria-label", t("setting_emergency"));
      emergencyIn.placeholder = t("setting_emergency");
    }
    const clearEmBtn = document.getElementById("setting-clear-emergency-btn");
    if (clearEmBtn) clearEmBtn.textContent = t("clear_emergency");
    if (slotIn) {
      slotIn.setAttribute("aria-label", t("setting_slot"));
      slotIn.placeholder = t("setting_slot");
    }
    if (refIn) {
      refIn.setAttribute("aria-label", t("setting_ref"));
      refIn.placeholder = t("setting_ref");
    }
    if (saveBtn) saveBtn.textContent = t("setting_save");
    if (resetPrefsBtn) resetPrefsBtn.textContent = t("reset_prefs");
  }

  function renderSettings(client) {
    const emWrap = document.getElementById("emergency-setting-wrap");
    if (emWrap) emWrap.hidden = !isAdmin;
    const list = document.getElementById("settings-list");
    if (!list) return;
    clearChildren(list);
    if (!familyPrefs && !personalPrefs) return;
    const effLang = personalPrefs?.language || familyPrefs?.language || "en";
    const langSrc = personalPrefs?.language ? "source_personal" : "source_family";
    const effSess = personalPrefs?.session_seconds || familyPrefs?.session_seconds || 300;
    const sessSrc = personalPrefs?.session_seconds ? "source_personal" : "source_family";
    const effEm = personalPrefs?.emergency_number || familyPrefs?.emergency_number || "";
    const emSrc = personalPrefs?.emergency_number ? "source_personal" : "source_family";
    const meta = document.createElement("p");
    const emPart = effEm ? ` | ${t("emergency_label")}: ${effEm} (${t(emSrc)})` : "";
    meta.textContent =
      `${t("language")}: ${effLang} (${t(langSrc)}) | ${t("session_label")}: ${effSess}s (${t(sessSrc)})${emPart}`;
    list.appendChild(meta);
    const famMap = new Map((familyPrefs?.bindings || []).map((b) => [b.slot, b.reference]));
    const persMap = new Map((personalPrefs?.bindings || []).map((b) => [b.slot, b.reference]));
    const slots = Array.from(new Set([...famMap.keys(), ...persMap.keys()])).sort();
    for (const slot of slots) {
      const isPersonal = persMap.has(slot);
      const val = isPersonal ? persMap.get(slot) : famMap.get(slot);
      const row = document.createElement("article");
      row.className = "card";
      const label = document.createElement("p");
      label.textContent = `${slot}: ${val} (${t(isPersonal ? "source_personal" : "source_family")})`;
      row.appendChild(label);
      if (isPersonal && personalPrefs) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.disabled = savingSettings;
        btn.textContent = t("reset_override");
        btn.setAttribute("data-action", "reset_slot");
        btn.setAttribute("aria-label", `${t("reset_override")}: ${slot}`);
        btn.addEventListener("click", () => {
          const kept = (personalPrefs.bindings || []).filter((b) => b.slot !== slot);
          const next = { ...personalPrefs, format: "homie.preferences/1", bindings: kept };
          if (typeof client.savePreferences === "function" && client.savePreferences(next, "personal")) {
            savingSettings = true;
            renderSettings(client);
          }
        });
        row.appendChild(btn);
      }
      list.appendChild(row);
    }
  }

  function renderGrants(client) {
    const list = document.getElementById("grants-list");
    if (!list) return;
    clearChildren(list);
    if (grants.size === 0) {
      if (!isOnline) return;
      const empty = document.createElement("p");
      empty.textContent = t("grants_empty");
      list.appendChild(empty);
      return;
    }
    for (const grant of grants.values()) {
      const isStopping = stoppingGrants.has(grant.grant_id);
      const card = document.createElement("article");
      card.className = "card";
      const title = document.createElement("h3");
      title.textContent = formatGrantTitle(grant);
      const patchEl = document.createElement("p");
      patchEl.className = "patch-name";
      patchEl.textContent = grant.patch_name
        ? `${t("patch_label")}: ${String(grant.patch_name)}`
        : "";
      const receiver = document.createElement("p");
      receiver.textContent = grant.receiver
        ? `${t("receiver_label")}: ${String(grant.receiver)}`
        : "";
      const who = document.createElement("p");
      who.textContent = grant.granted_by
        ? `${t("granted_by")}: ${String(grant.granted_by)}`
        : "";
      const ends = document.createElement("p");
      ends.textContent = `${t("ends_label")}: ${formatEndsAt(grant.ends_at)}`;
      const stopBtn = document.createElement("button");
      stopBtn.type = "button";
      stopBtn.disabled = isStopping;
      stopBtn.textContent = isStopping ? t("stopping_grant") : t("stop_grant");
      stopBtn.setAttribute("aria-label", `${t("stop_grant")}: ${title.textContent}`);
      stopBtn.addEventListener("click", () => {
        if (typeof client.stopGrant === "function" && client.stopGrant(grant.grant_id)) {
          stoppingGrants.add(grant.grant_id);
          renderGrants(client);
        }
      });
      card.append(title, patchEl, receiver, who, ends, stopBtn);
      list.appendChild(card);
    }
  }

  function renderPrivateAnswers() {
    const list = document.getElementById("private-answers-list");
    if (!list) return;
    clearChildren(list);
    for (const [id, ans] of privateAnswers.entries()) {
      const card = document.createElement("article");
      card.className = "card private-answer";
      card.setAttribute("data-private-answer-id", String(id));
      const body = document.createElement("p");
      body.textContent = String(ans.shown || ans.spoken || "");
      card.appendChild(body);
      if (Array.isArray(ans.lines) && ans.lines.length > 0) {
        const ul = document.createElement("ul");
        for (const line of ans.lines) {
          const li = document.createElement("li");
          li.textContent = String(line);
          ul.appendChild(li);
        }
        card.appendChild(ul);
      }
      const doneBtn = document.createElement("button");
      doneBtn.type = "button";
      doneBtn.setAttribute("data-action", "dismiss_private");
      doneBtn.textContent = t("done_btn");
      doneBtn.addEventListener("click", () => {
        privateAnswers.delete(id);
        renderPrivateAnswers();
      });
      card.appendChild(doneBtn);
      list.appendChild(card);
    }
  }

  function renderApprovals(client) {
    const list = document.getElementById("approvals-list");
    if (!list) return;
    clearChildren(list);
    if (pending.size === 0) {
      const empty = document.createElement("p");
      empty.textContent = t(isOnline ? "empty" : "not_connected");
      list.appendChild(empty);
      return;
    }
    for (const approval of pending.values()) {
      const isSending = sending.has(approval.approval_id);
      const card = document.createElement("article");
      card.className = "card";
      const title = document.createElement("h2");
      title.textContent = formatTitle(approval.title);
      const patchEl = document.createElement("p");
      patchEl.className = "patch-name";
      patchEl.textContent = approval.patch_name
        ? `${t("patch_label")}: ${String(approval.patch_name)}`
        : "";
      const details = document.createElement("p");
      details.textContent = formatDetails(approval.details);
      const receiver = document.createElement("p");
      receiver.textContent = approval.receiver
        ? `${t("receiver_label")}: ${String(approval.receiver)}`
        : "";
      const undo = document.createElement("p");
      undo.textContent = approval.undoable ? t("can_undo") : t("cannot_undo");

      const claimWrap = document.createElement("label");
      const claimBox = document.createElement("input");
      claimBox.type = "checkbox";
      claimBox.disabled = isSending;
      claimBox.setAttribute("aria-label", `${t("claim")}: ${approval.title}`);
      const claimText = document.createElement("span");
      claimText.textContent = t("claim");
      claimWrap.append(claimBox, claimText);

      const offers = Array.isArray(approval.offers) ? approval.offers : ["once"];
      let untilSelect = null;
      let untilPreview = null;
      const complete = isApprovalComplete(approval);
      const controls = [title, patchEl, details, receiver, undo, claimWrap];
      if (!complete) {
        const warn = document.createElement("p");
        warn.setAttribute("data-role", "incomplete-warning");
        warn.textContent = t("approval_incomplete");
        controls.push(warn);
      }
      if (offers.includes("until")) {
        const untilLabel = document.createElement("label");
        untilLabel.textContent = t("until_label");
        untilSelect = document.createElement("select");
        untilSelect.disabled = isSending;
        untilSelect.setAttribute("aria-label", t("until_label"));
        let chosen = selectedUntil.get(approval.approval_id);
        if (!chosen) {
          chosen = untilFromNow(UNTIL_OPTIONS[1]);
          selectedUntil.set(approval.approval_id, chosen);
        }
        const choices = new Map();
        for (const secs of UNTIL_OPTIONS) {
          const opt = document.createElement("option");
          opt.value = String(secs);
          // The chosen time stays as it was chosen, also when the card is drawn again.
          opt.textContent = untilText(secs === chosen.secs ? chosen : untilFromNow(secs));
          untilSelect.appendChild(opt);
          choices.set(secs, opt);
        }
        untilSelect.value = String(chosen.secs);
        untilPreview = document.createElement("p");
        untilPreview.textContent = formatEpoch(chosen.epoch);
        untilSelect.addEventListener("change", () => {
          const next = untilFromNow(Number(untilSelect.value || UNTIL_OPTIONS[1]));
          choices.get(next.secs).textContent = untilText(next);
          selectedUntil.set(approval.approval_id, next);
          untilPreview.textContent = formatEpoch(next.epoch);
        });
        controls.push(untilLabel, untilSelect, untilPreview);
      }

      const actions = document.createElement("div");
      actions.className = "actions";
      for (const lasts of offers) {
        const key = lasts === "always" ? "yes_always" : lasts === "until" ? "yes_until" : "yes_once";
        const btn = document.createElement("button");
        btn.type = "button";
        btn.disabled = isSending || !complete;
        btn.textContent = t(key);
        btn.setAttribute("data-action", key);
        btn.setAttribute("aria-label", `${t(key)}: ${approval.title}`);
        btn.addEventListener("click", () => {
          let until = 0;
          if (lasts === "until") {
            const chosen = selectedUntil.get(approval.approval_id);
            const nowSec = Math.floor(Date.now() / 1000);
            if (!chosen || chosen.epoch <= nowSec) {
              if (untilPreview) untilPreview.textContent = t("until_expired");
              return;
            }
            until = chosen.epoch;
          }
          if (client.approve(approval, { decision: "yes", lasts, until, claim: Boolean(claimBox.checked) })) {
            sending.add(approval.approval_id);
            if (claimBox.checked) claimedApprovals.add(approval.approval_id);
            renderApprovals(client);
          }
        });
        actions.appendChild(btn);
      }
      const noBtn = document.createElement("button");
      noBtn.type = "button";
      noBtn.disabled = isSending;
      noBtn.textContent = t("no");
      noBtn.setAttribute("data-action", "no");
      noBtn.setAttribute("aria-label", `${t("no")}: ${approval.title}`);
      noBtn.addEventListener("click", () => {
        if (client.approve(approval, { decision: "no", claim: false })) {
          sending.add(approval.approval_id);
          renderApprovals(client);
        }
      });
      actions.appendChild(noBtn);
      if (isSending) {
        const note = document.createElement("p");
        note.textContent = t("sending");
        controls.push(note);
      }
      controls.push(actions);
      card.append(...controls);
      list.appendChild(card);
    }
  }

  function settingProblem(slot, ref, language, session, emergency) {
    if (!slot && !ref && !language && !session && !emergency) return "nothing_to_save";
    if (Boolean(slot) !== Boolean(ref)) return "setting_incomplete";
    const secs = Number(session || 0);
    const possible = Number.isInteger(secs) && secs >= 0 && secs <= MAX_SESSION_SECONDS;
    return possible ? "" : "session_range";
  }

  function clearSettingInputs() {
    for (const id of ["setting-slot", "setting-ref", "setting-lang", "setting-session", "setting-emergency"]) {
      const el = document.getElementById(id);
      if (el) el.value = "";
    }
  }

  function clearPrivateState(client) {
    pending.clear();
    sending.clear();
    claimedApprovals.clear();
    privateAnswers.clear();
    selectedUntil.clear();
    grants.clear();
    stoppingGrants.clear();
    familyPrefs = null;
    personalPrefs = null;
    savingSettings = false;
    isAdmin = false;
    clearSettingInputs();
    renderPrivateAnswers();
    renderApprovals(client);
    renderGrants(client);
    renderSettings(client);
    if (activityPanel) activityPanel.clear();
    if (listsPanel) listsPanel.clear();
    if (membersPanel) membersPanel.clear();
    if (memoryPanel) memoryPanel.clear();
  }

  let activityPanel = null;
  let listsPanel = null;
  let membersPanel = null;
  let memoryPanel = null;

  function start() {
    if (!globalScope.HomieClient) return;
    const status = document.getElementById("status-banner");
    const langSelect = document.getElementById("lang-select");
    const pairBtn = document.getElementById("pair-btn");
    const pairCode = document.getElementById("pair-code");
    const client = globalScope.HomieClient.createHomieClient({
      onEvent(evt) {
        if (evt.kind === "state") {
          isOnline = evt.state === "online";
          if (isOnline) switching = false;
          if (evt.state === "offline") clearPrivateState(client);
          else {
            renderApprovals(client);
            renderGrants(client);
            if (isOnline && activityPanel) void activityPanel.load();
            if (isOnline && listsPanel) void listsPanel.load();
            if (isOnline && membersPanel) void membersPanel.load();
            if (isOnline && memoryPanel) void memoryPanel.load();
          }
          if (status) {
            status.textContent =
              evt.state === "online" ? "" : t(evt.state === "connecting" ? "loading" : "offline");
          }
        } else if (evt.kind === "approval" && evt.approval) {
          if (switching) return;
          pending.set(evt.approval.approval_id, evt.approval);
          if (closedNote && status) status.textContent = "";
          closedNote = false;
          renderApprovals(client);
        } else if (evt.kind === "answer" && evt.answer) {
          const rid = evt.answer.request_id;
          const wasPending = pending.delete(rid);
          // A card that this phone did not answer was cancelled, answered elsewhere or expired.
          closedNote = !sending.delete(rid) && wasPending;
          if (savingSettings && String(rid).startsWith("pref-")) {
            savingSettings = false;
            if (evt.answer.status === "done") clearSettingInputs();
            renderSettings(client);
          }
          const wasClaimed = claimedApprovals.delete(rid);
          const wasGrant = stoppingGrants.delete(rid) || grants.has(rid);
          if (wasGrant) {
            if (evt.answer.status === "done") grants.delete(rid);
            renderGrants(client);
          }
          const said = String(evt.answer.shown || evt.answer.spoken || "");
          const isPrivateCard =
            evt.answer.status === "done" &&
            Boolean(said) &&
            !wasGrant &&
            !String(rid).startsWith("pref-") &&
            (wasClaimed || !wasPending);
          if (isPrivateCard) {
            privateAnswers.set(rid, evt.answer);
            renderPrivateAnswers();
          }
          renderApprovals(client);
          if (status && !isPrivateCard) {
            status.textContent = closedNote ? t("question_closed") : said;
          }
          if (wasPending && typeof client.refresh === "function") client.refresh();
        } else if (evt.kind === "grant" && evt.grant) {
          if (evt.grant.stopped) grants.delete(evt.grant.grant_id);
          else grants.set(evt.grant.grant_id, evt.grant);
          renderGrants(client);
        } else if (evt.kind === "grants" && Array.isArray(evt.grants)) {
          grants.clear();
          for (const g of evt.grants) grants.set(g.grant_id, g);
          renderGrants(client);
        } else if (evt.kind === "settings") {
          const hasDraft = [
            "setting-slot",
            "setting-ref",
            "setting-lang",
            "setting-session",
            "setting-emergency",
          ].some((id) => {
            const el = document.getElementById(id);
            return Boolean(el && String(el.value || "").trim());
          });
          if (!hasDraft || savingSettings || !familyPrefs) {
            familyPrefs = evt.family || null;
            personalPrefs = evt.personal || null;
          }
          savingSettings = false;
          renderSettings(client);
        } else if (evt.kind === "please_update" && status) {
          status.textContent = t("please_update");
        } else if (evt.kind === "error" && PAIR_REFUSED[evt.detail]) {
          pairProblem = PAIR_REFUSED[evt.detail];
        } else if (evt.kind === "error" && status) {
          status.textContent =
            evt.detail === "storage_clear_failed" ? t("sign_out_failed") : t("error");
        }
      },
    });
    if (globalScope.HomieActivity) {
      activityPanel = globalScope.HomieActivity.createActivityPanel({ client, t });
      activityPanel.bind();
    }
    if (globalScope.HomieLists) {
      listsPanel = globalScope.HomieLists.createListsPanel({ client, t });
      listsPanel.bind();
    }
    if (globalScope.HomieMembers) {
      membersPanel = globalScope.HomieMembers.createMembersPanel({
        client,
        t,
        onAdminChange(allowed) {
          isAdmin = Boolean(allowed);
          const emWrap = document.getElementById("emergency-setting-wrap");
          if (emWrap) emWrap.hidden = !isAdmin;
        },
      });
      membersPanel.bind();
    }
    if (globalScope.HomieMemory) {
      memoryPanel = globalScope.HomieMemory.createMemoryPanel({ client, t });
      memoryPanel.bind();
    }
    if (langSelect) {
      langSelect.addEventListener("change", () => {
        lang = langSelect.value;
        document.documentElement.lang = lang;
        applyStaticLabels();
        renderPrivateAnswers();
        renderApprovals(client);
        renderGrants(client);
        renderSettings(client);
        if (activityPanel) activityPanel.render();
        if (listsPanel) listsPanel.render();
        if (membersPanel) membersPanel.render();
        if (memoryPanel) memoryPanel.render();
      });
    }
    if (pairBtn && pairCode) {
      pairBtn.addEventListener("click", async () => {
        switching = true;
        isOnline = false;
        if (typeof client.disconnect === "function") client.disconnect();
        clearPrivateState(client);
        pairProblem = "offline";
        try {
          if (await client.pair(pairCode.value)) {
            pairCode.value = "";
            client.connect();
          } else if (status) {
            status.textContent = t(pairProblem);
          }
        } catch {
          clearPrivateState(client);
          if (status) status.textContent = t("offline");
        }
      });
    }
    const signOutBtn = document.getElementById("sign-out-btn");
    if (signOutBtn) {
      signOutBtn.addEventListener("click", () => {
        const cleared = typeof client.signOut === "function" ? client.signOut() : true;
        clearPrivateState(client);
        if (status) {
          status.textContent = cleared === false ? t("sign_out_failed") : t("offline");
        }
      });
    }
    const saveBtn = document.getElementById("setting-save-btn");
    const resetPrefsBtn = document.getElementById("setting-reset-prefs-btn");
    const scopeSel = document.getElementById("setting-scope");
    if (scopeSel) scopeSel.addEventListener("change", clearSettingInputs);
    const slotIn = document.getElementById("setting-slot");
    const refIn = document.getElementById("setting-ref");
    const langIn = document.getElementById("setting-lang");
    const sessIn = document.getElementById("setting-session");
    const emergencyIn = document.getElementById("setting-emergency");
    if (saveBtn) {
      saveBtn.addEventListener("click", () => {
        const scope = scopeSel && scopeSel.value === "family" ? "family" : "personal";
        const base = scope === "family" ? familyPrefs : personalPrefs;
        if (!base) return;
        const slot = slotIn ? String(slotIn.value || "").trim() : "";
        const ref = refIn ? String(refIn.value || "").trim() : "";
        const rawSess = sessIn ? String(sessIn.value || "").trim() : "";
        const rawEm = isAdmin && emergencyIn ? String(emergencyIn.value || "").trim() : "";
        const problem = settingProblem(slot, ref, langIn ? langIn.value : "", rawSess, rawEm);
        if (problem) {
          if (status) status.textContent = t(problem);
          return;
        }
        let bindings = Array.isArray(base.bindings) ? [...base.bindings] : [];
        if (slot && ref) {
          bindings = [...bindings.filter((b) => b.slot !== slot), { slot, reference: ref }];
        }
        const nextLang = langIn && langIn.value ? String(langIn.value) : (base.language || "");
        const nextSess = rawSess !== "" ? Number(rawSess) : Number(base.session_seconds || 0);
        const nextEm = rawEm !== "" ? rawEm : String(base.emergency_number || "");
        const next = {
          ...base,
          format: "homie.preferences/1",
          language: nextLang,
          session_seconds: nextSess,
          emergency_number: nextEm,
          bindings,
        };
        if (typeof client.savePreferences === "function" && client.savePreferences(next, scope)) {
          savingSettings = true;
          renderSettings(client);
        }
      });
    }
    if (resetPrefsBtn) {
      resetPrefsBtn.addEventListener("click", () => {
        if (!personalPrefs) return;
        const next = {
          ...personalPrefs,
          format: "homie.preferences/1",
          language: "",
          session_seconds: 0,
        };
        if (typeof client.savePreferences === "function" && client.savePreferences(next, "personal")) {
          savingSettings = true;
          renderSettings(client);
        }
      });
    }
    const clearEmBtn = document.getElementById("setting-clear-emergency-btn");
    if (clearEmBtn) {
      clearEmBtn.addEventListener("click", () => {
        if (!isAdmin) return;
        const scope = scopeSel && scopeSel.value === "family" ? "family" : "personal";
        const base = scope === "family" ? familyPrefs : personalPrefs;
        if (!base) return;
        const next = { ...base, format: "homie.preferences/1", emergency_number: "" };
        if (emergencyIn) emergencyIn.value = "";
        if (typeof client.savePreferences === "function" && client.savePreferences(next, scope)) {
          savingSettings = true;
          renderSettings(client);
        }
      });
    }
    applyStaticLabels();
    renderApprovals(client);
    renderGrants(client);
    if (typeof client.hasStoredToken === "function" && client.hasStoredToken()) {
      client.connect();
    }
  }

  globalScope.HomieScreens = { formatDetails, isApprovalComplete };

  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", start);
  }
})(window);
