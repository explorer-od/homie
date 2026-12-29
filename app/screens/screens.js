// Phone screens renderer: textContent only, with EN/HI/MR wording (PHN-1..3, SCR-1..3).

(function initHomieScreens(globalScope) {
  const STRINGS = {
    en: {
      language: "Language",
      pair_code: "Pairing code",
      pair_btn: "Pair",
      pair_aria: "Pair phone",
      waiting_aria: "Waiting approvals",
      grants_heading: "Active permissions",
      grants_empty: "No active wider permissions.",
      stop_grant: "Stop permission",
      stopping_grant: "Stopping...",
      granted_by: "Given by",
      ends_label: "Ends",
      until_stopped: "Until stopped",
      receiver_label: "Receiver",
      offline: "Offline. Reconnect before answering.",
      loading: "Loading...",
      sending: "Sending answer...",
      empty: "Nothing waiting right now.",
      error: "Something went wrong. Please try again.",
      please_update: "Please update this page to read a newer reply.",
      yes_once: "Yes, once",
      yes_until: "Yes, until later",
      yes_always: "Yes, always",
      until_label: "Allow until",
      until_expired: "Selected deadline expired. Choose a new time.",
      dur_900: "15 minutes",
      dur_3600: "1 hour",
      dur_14400: "4 hours",
      no: "No",
      claim: "Handle privately on my phone",
      can_undo: "Can be undone",
      cannot_undo: "Cannot be undone",
    },
    hi: {
      language: "भाषा",
      pair_code: "जोड़ने का कोड",
      pair_btn: "जोड़ें",
      pair_aria: "फ़ोन जोड़ें",
      waiting_aria: "प्रतीक्षारत अनुमतियाँ",
      grants_heading: "सक्रिय अनुमतियाँ",
      grants_empty: "कोई सक्रिय बड़ी अनुमति नहीं है।",
      stop_grant: "अनुमति रोकें",
      stopping_grant: "रोका जा रहा है...",
      granted_by: "अनुमति दी",
      ends_label: "समाप्ति",
      until_stopped: "रोकने तक",
      receiver_label: "प्राप्तकर्ता",
      offline: "ऑफ़लाइन। उत्तर देने से पहले फिर जुड़ें।",
      loading: "लोड हो रहा है...",
      sending: "उत्तर भेजा जा रहा है...",
      empty: "अभी कुछ प्रतीक्षा में नहीं है।",
      error: "कुछ गलत हुआ। कृपया फिर प्रयास करें।",
      please_update: "नया उत्तर देखने के लिए कृपया यह पेज अपडेट करें।",
      yes_once: "हाँ, एक बार",
      yes_until: "हाँ, कुछ समय के लिए",
      yes_always: "हाँ, हमेशा",
      until_label: "कब तक अनुमति दें",
      until_expired: "चुना गया समय समाप्त हो गया। कृपया नया समय चुनें।",
      dur_900: "15 मिनट",
      dur_3600: "1 घंटा",
      dur_14400: "4 घंटे",
      no: "नहीं",
      claim: "मेरे फ़ोन पर निजी रूप से संभालें",
      can_undo: "वापस लिया जा सकता है",
      cannot_undo: "वापस नहीं लिया जा सकता",
    },
    mr: {
      language: "भाषा",
      pair_code: "जोडणी कोड",
      pair_btn: "जोडा",
      pair_aria: "फोन जोडा",
      waiting_aria: "प्रलंबित परवानग्या",
      grants_heading: "सक्रिय परवानग्या",
      grants_empty: "कोणतीही सक्रिय मोठी परवानगी नाही.",
      stop_grant: "परवानगी थांबवा",
      stopping_grant: "थांबवत आहे...",
      granted_by: "परवानगी दिली",
      ends_label: "संपते",
      until_stopped: "थांबवेपर्यंत",
      receiver_label: "प्राप्तकर्ता",
      offline: "ऑफलाइन. उत्तर देण्यापूर्वी पुन्हा जोडा.",
      loading: "लोड होत आहे...",
      sending: "उत्तर पाठवले जात आहे...",
      empty: "सध्या काहीही प्रलंबित नाही.",
      error: "काहीतरी चुकले. कृपया पुन्हा प्रयत्न करा.",
      please_update: "नवीन उत्तर पाहण्यासाठी कृपया हे पेज अपडेट करा.",
      yes_once: "हो, एकदाच",
      yes_until: "हो, काही काळासाठी",
      yes_always: "हो, नेहमी",
      until_label: "कधीपर्यंत परवानगी द्यावी",
      until_expired: "निवडलेली वेळ संपली आहे. कृपया नवीन वेळ निवडा.",
      dur_900: "15 मिनिटे",
      dur_3600: "1 तास",
      dur_14400: "4 तास",
      no: "नाही",
      claim: "माझ्या फोनवर खाजगीरित्या हाताळा",
      can_undo: "मागे घेता येते",
      cannot_undo: "मागे घेता येत नाही",
    },
  };

  const UNTIL_OPTIONS = [900, 3600, 14400];
  let lang = "en";
  let isOnline = false;
  let switching = false;
  const pending = new Map();
  const sending = new Set();
  const selectedUntil = new Map();
  const grants = new Map();
  const stoppingGrants = new Set();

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

  function formatDeadline(secondsAhead) {
    return formatEpoch(Math.floor(Date.now() / 1000) + secondsAhead);
  }

  function applyStaticLabels() {
    const byId = (id) => document.getElementById(id);
    const set = (id, key, aria) => {
      const el = byId(id);
      if (!el) return;
      if (key) el.textContent = t(key);
      if (aria) el.setAttribute("aria-label", t(aria));
    };
    set("lang-label", "language");
    set("lang-select", "", "language");
    set("pair-label", "pair_code");
    set("pair-code", "", "pair_code");
    set("pair-btn", "pair_btn", "pair_aria");
    set("approvals-list", "", "waiting_aria");
    set("grants-heading", "grants_heading");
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
      card.append(title, receiver, who, ends, stopBtn);
      list.appendChild(card);
    }
  }

  function renderApprovals(client) {
    const list = document.getElementById("approvals-list");
    if (!list) return;
    clearChildren(list);
    if (pending.size === 0) {
      const empty = document.createElement("p");
      empty.textContent = t("empty");
      list.appendChild(empty);
      return;
    }
    for (const approval of pending.values()) {
      const isSending = sending.has(approval.approval_id);
      const card = document.createElement("article");
      card.className = "card";
      const title = document.createElement("h2");
      title.textContent = formatTitle(approval.title);
      const details = document.createElement("p");
      details.textContent = String(approval.details || "");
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
      const controls = [title, details, receiver, undo, claimWrap];
      if (offers.includes("until")) {
        const untilLabel = document.createElement("label");
        untilLabel.textContent = t("until_label");
        untilSelect = document.createElement("select");
        untilSelect.disabled = isSending;
        untilSelect.setAttribute("aria-label", t("until_label"));
        for (const secs of UNTIL_OPTIONS) {
          const opt = document.createElement("option");
          opt.value = String(secs);
          opt.textContent = `${t(`dur_${secs}`)} (${formatDeadline(secs)})`;
          untilSelect.appendChild(opt);
        }
        let chosen = selectedUntil.get(approval.approval_id);
        if (!chosen) {
          const secs = UNTIL_OPTIONS[1];
          chosen = { secs, epoch: Math.floor(Date.now() / 1000) + secs };
          selectedUntil.set(approval.approval_id, chosen);
        }
        untilSelect.value = String(chosen.secs);
        untilPreview = document.createElement("p");
        untilPreview.textContent = formatEpoch(chosen.epoch);
        untilSelect.addEventListener("change", () => {
          const secs = Number(untilSelect.value || UNTIL_OPTIONS[1]);
          const next = { secs, epoch: Math.floor(Date.now() / 1000) + secs };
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
        btn.disabled = isSending;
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

  function clearPrivateState(client) {
    pending.clear();
    sending.clear();
    grants.clear();
    stoppingGrants.clear();
    renderApprovals(client);
    renderGrants(client);
  }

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
          else renderGrants(client);
          if (status) {
            status.textContent =
              evt.state === "online" ? "" : t(evt.state === "connecting" ? "loading" : "offline");
          }
        } else if (evt.kind === "approval" && evt.approval) {
          if (switching) return;
          pending.set(evt.approval.approval_id, evt.approval);
          renderApprovals(client);
        } else if (evt.kind === "answer" && evt.answer) {
          const rid = evt.answer.request_id;
          const wasPending = pending.delete(rid);
          sending.delete(rid);
          selectedUntil.delete(rid);
          const wasGrant = stoppingGrants.delete(rid) || grants.has(rid);
          if (wasGrant) {
            if (evt.answer.status === "done") grants.delete(rid);
            renderGrants(client);
          }
          renderApprovals(client);
          if (status) status.textContent = String(evt.answer.shown || evt.answer.spoken || "");
          if (wasPending && typeof client.refresh === "function") client.refresh();
        } else if (evt.kind === "grant" && evt.grant) {
          if (switching) return;
          if (evt.grant.stopped) grants.delete(evt.grant.grant_id);
          else grants.set(evt.grant.grant_id, evt.grant);
          renderGrants(client);
        } else if (evt.kind === "grants" && Array.isArray(evt.grants)) {
          if (switching) return;
          grants.clear();
          for (const g of evt.grants) grants.set(g.grant_id, g);
          renderGrants(client);
        } else if (evt.kind === "please_update" && status) {
          status.textContent = t("please_update");
        } else if (evt.kind === "error" && status) {
          status.textContent = t("error");
        }
      },
    });
    if (langSelect) {
      langSelect.addEventListener("change", () => {
        lang = langSelect.value;
        document.documentElement.lang = lang;
        applyStaticLabels();
        renderApprovals(client);
        renderGrants(client);
      });
    }
    if (pairBtn && pairCode) {
      pairBtn.addEventListener("click", async () => {
        switching = true;
        isOnline = false;
        if (typeof client.disconnect === "function") client.disconnect();
        clearPrivateState(client);
        try {
          if (await client.pair(pairCode.value)) client.connect();
          else if (status) status.textContent = t("offline");
        } catch {
          clearPrivateState(client);
          if (status) status.textContent = t("offline");
        }
      });
    }
    applyStaticLabels();
    renderApprovals(client);
    renderGrants(client);
  }

  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", start);
  }
})(window);
