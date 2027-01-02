// Phone page client: pairing, WebSocket subprotocol auth, one-shot approvals (CLI-1, CLI-2, 018 R1).
// Token is persisted in same-origin localStorage and purged on Sign Out or server revocation.

(function initHomieClient(globalScope) {
  const TOKEN_STORAGE_KEY = "homie_phone_token";

  function readStoredToken() {
    try {
      return globalScope.localStorage ? String(globalScope.localStorage.getItem(TOKEN_STORAGE_KEY) || "") : "";
    } catch {
      return "";
    }
  }

  function writeStoredToken(value) {
    try {
      if (!globalScope.localStorage) return false;
      if (value) globalScope.localStorage.setItem(TOKEN_STORAGE_KEY, value);
      else globalScope.localStorage.removeItem(TOKEN_STORAGE_KEY);
      return true;
    } catch {
      return false;
    }
  }

  function clearStoredToken(expectedToken, { mustClear = false } = {}) {
    let storage;
    let current = "";
    try {
      storage = globalScope.localStorage;
      if (!storage) return true;
      current = String(storage.getItem(TOKEN_STORAGE_KEY) || "");
    } catch {
      return !mustClear;
    }
    if (!current || (expectedToken && current !== expectedToken)) {
      return true;
    }
    try {
      storage.removeItem(TOKEN_STORAGE_KEY);
      return true;
    } catch {
      try {
        storage.setItem(TOKEN_STORAGE_KEY, "");
        return true;
      } catch {
        return false;
      }
    }
  }

  function createHomieClient({
    baseUrl = "",
    onEvent = () => {},
    reconnectDelayMs = 1500,
    maxReconnectFailures = Infinity,
    sessionProbeTimeoutMs = 5000,
  } = {}) {
    let token = readStoredToken();
    let tokenPersisted = Boolean(token);
    let state = "offline";
    let socket = null;
    let shouldReconnect = false;
    let reconnectTimer = null;
    let probeTimer = null;
    let consecutiveFailures = 0;
    let pairGeneration = 0;
    let latestFamily = null;
    let latestPersonal = null;
    const sentApprovals = new Set();
    const activeGrants = new Map();

    function emit(event) {
      onEvent({ state, ...event });
    }

    function setState(next) {
      state = next;
      emit({ kind: "state", state });
    }

    function clearProbeTimer() {
      if (probeTimer !== null) {
        clearTimeout(probeTimer);
        probeTimer = null;
      }
    }

    function clearReconnectTimer() {
      clearProbeTimer();
      if (reconnectTimer !== null) {
        clearTimeout(reconnectTimer);
        reconnectTimer = null;
      }
    }

    function scheduleReconnect() {
      if (!shouldReconnect || !token || reconnectDelayMs <= 0) {
        return;
      }
      if (consecutiveFailures >= maxReconnectFailures) {
        shouldReconnect = false;
        emit({ kind: "error", detail: "reconnect_stopped" });
        return;
      }
      clearReconnectTimer();
      const delay = Math.min(reconnectDelayMs * Math.pow(2, Math.min(consecutiveFailures, 4)), 30000);
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        if (shouldReconnect && token && !socket) {
          connect();
        }
      }, delay);
    }

    async function pair(code, label = "Phone") {
      pairGeneration += 1;
      const attempt = pairGeneration;
      // Invalidate any previous phone session before attempting a new pairing (R10).
      const previousToken = token;
      const wasPersisted = tokenPersisted;
      token = "";
      const cleared = clearStoredToken(previousToken, { mustClear: wasPersisted });
      if (cleared) tokenPersisted = false;
      sentApprovals.clear();
      latestFamily = null;
      latestPersonal = null;
      consecutiveFailures = 0;
      disconnect();
      if (!cleared) {
        emit({ kind: "error", detail: "storage_clear_failed" });
        return false;
      }
      let resp;
      try {
        resp = await fetch(`${baseUrl}/pair`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            format: "homie.pair/1",
            code: String(code || "").trim(),
            label: String(label || "Phone"),
            parts: ["screen"],
          }),
        });
      } catch {
        if (attempt === pairGeneration) {
          emit({ kind: "error", detail: "pair_network_error" });
        }
        return false;
      }
      if (attempt !== pairGeneration) {
        return false;
      }
      if (!resp.ok) {
        emit({ kind: "error", detail: `pair_failed_${resp.status}` });
        return false;
      }
      const data = await resp.json();
      if (attempt !== pairGeneration) {
        return false;
      }
      const nextToken = String(data.token || "");
      token = nextToken;
      tokenPersisted = Boolean(token) && writeStoredToken(token);
      consecutiveFailures = 0;
      return Boolean(token);
    }

    function connect() {
      if (!token) {
        emit({ kind: "error", detail: "not_paired" });
        return;
      }
      clearReconnectTimer();
      shouldReconnect = true;
      if (socket) {
        const previous = socket;
        socket = null;
        previous.close();
      }
      setState("connecting");
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const wsUrl = baseUrl
        ? baseUrl.replace(/^http/, "ws") + "/ws"
        : `${proto}//${window.location.host}/ws`;
      const ws = new WebSocket(wsUrl, ["homie.v1", `homie.token.${token}`]);
      const auth = token;
      let wasOpen = false;
      socket = ws;
      ws.addEventListener("open", () => {
        if (ws !== socket) {
          return;
        }
        wasOpen = true;
        consecutiveFailures = 0;
          setState("online");
        try {
          ws.send(JSON.stringify({ format: "homie.hello/1", working_parts: ["screen"] }));
        } catch {
          emit({ kind: "error", detail: "send_failed" });
        }
      });
      ws.addEventListener("close", (evt) => {
        if (ws !== socket) {
          return;
        }
        socket = null;
        activeGrants.clear();
        const code = evt && typeof evt.code === "number" ? evt.code : 0;
        if (code === 1008) {
          shouldReconnect = false;
          token = "";
          if (!clearStoredToken(auth)) {
            emit({ kind: "error", detail: "storage_clear_failed" });
          }
          setState("offline");
          emit({ kind: "error", detail: "revoked" });
          return;
        }
        if (!wasOpen) {
          const gen = pairGeneration;
          let settled = false;
          setState("offline");
          let myTimer = null;
          const finish = (isRevoked) => {
            if (settled) return;
            settled = true;
            if (myTimer !== null) {
              clearTimeout(myTimer);
              if (probeTimer === myTimer) probeTimer = null;
              myTimer = null;
            }
            if (gen !== pairGeneration || !shouldReconnect || socket) return;
            if (isRevoked) {
              shouldReconnect = false;
              token = "";
              if (!clearStoredToken(auth)) {
                emit({ kind: "error", detail: "storage_clear_failed" });
              }
              emit({ kind: "error", detail: "revoked" });
              return;
            }
            consecutiveFailures += 1;
            scheduleReconnect();
          };
          clearProbeTimer();
          if (sessionProbeTimeoutMs > 0) {
            myTimer = setTimeout(() => finish(false), sessionProbeTimeoutMs);
            probeTimer = myTimer;
          }
          Promise.resolve()
            .then(() =>
              fetch(`${baseUrl}/session`, { headers: { Authorization: `Bearer ${auth}` } })
            )
            .then((resp) => finish(Boolean(resp && resp.status === 401)))
            .catch(() => finish(false));
          return;
        }
        setState("offline");
        scheduleReconnect();
      });
      ws.addEventListener("error", () => {
        if (ws !== socket) {
          return;
        }
        emit({ kind: "error", detail: "socket_error" });
      });
      ws.addEventListener("message", (evt) => {
        if (ws !== socket) {
          return;
        }
        let msg;
        try {
          msg = JSON.parse(String(evt.data));
        } catch {
          emit({ kind: "error", detail: "invalid_json" });
          return;
        }
        const fmt = String(msg && msg.format ? msg.format : "");
        if (fmt === "homie.approval/1") {
          emit({ kind: "approval", approval: msg });
        } else if (fmt === "homie.answer/1") {
          emit({ kind: "answer", answer: msg });
        } else if (fmt === "homie.grant/1") {
          if (msg.stopped) {
            activeGrants.delete(msg.grant_id);
          } else {
            activeGrants.set(msg.grant_id, msg);
          }
          emit({ kind: "grant", grant: msg });
        } else if (fmt === "homie.preferences/1") {
          if (msg.scope === "family") latestFamily = msg;
          else latestPersonal = msg;
          emit({ kind: "settings", family: latestFamily, personal: latestPersonal });
        } else {
          emit({ kind: "please_update", detail: fmt });
        }
      });
    }

    function refresh() {
      if (state !== "online" || !socket || socket.readyState !== 1) {
        return false;
      }
      try {
        socket.send(JSON.stringify({ format: "homie.hello/1", working_parts: ["screen"] }));
        return true;
      } catch {
        emit({ kind: "error", detail: "send_failed" });
        return false;
      }
    }

    function approve(approval, { decision, lasts = "once", until = 0, claim = false }) {
      if (state !== "online" || !socket || sentApprovals.has(approval.approval_id)) {
        return false;
      }
      if (socket.readyState !== 1) {
        emit({ kind: "error", detail: "socket_not_open" });
        return false;
      }
      const payload = JSON.stringify({
        ...approval,
        format: "homie.approval/1",
        decision,
        lasts,
        until,
        claim,
      });
      try {
        socket.send(payload);
      } catch {
        emit({ kind: "error", detail: "send_failed" });
        return false;
      }
      sentApprovals.add(approval.approval_id);
      return true;
    }

    function stopGrant(grantId) {
      if (state !== "online" || !socket || socket.readyState !== 1) {
        emit({ kind: "error", detail: "socket_not_open" });
        return false;
      }
      const grant = activeGrants.get(grantId);
      if (!grant) {
        return false;
      }
      try {
        socket.send(JSON.stringify({ ...grant, format: "homie.grant/1", stopped: true }));
        return true;
      } catch {
        emit({ kind: "error", detail: "send_failed" });
        return false;
      }
    }

    function savePreferences(prefs, scope = "personal") {
      if (state !== "online" || !socket || socket.readyState !== 1) {
        emit({ kind: "error", detail: "socket_not_open" });
        return false;
      }
      try {
        socket.send(JSON.stringify({ ...prefs, format: "homie.preferences/1", scope }));
        return true;
      } catch {
        emit({ kind: "error", detail: "send_failed" });
        return false;
      }
    }

    function handleHttpRevocation(auth, gen) {
      if (gen !== pairGeneration) return;
      token = "";
      if (!clearStoredToken(auth)) {
        emit({ kind: "error", detail: "storage_clear_failed" });
      }
      sentApprovals.clear();
      disconnect();
      emit({ kind: "error", detail: "revoked" });
    }

    async function fetchActivity(day = "") {
      if (!token) {
        return { ok: false, status: 401, data: { error: "not_paired" } };
      }
      const auth = token;
      const gen = pairGeneration;
      const query = day ? `?day=${encodeURIComponent(day)}` : "";
      try {
        const res = await fetch(`${baseUrl}/activity${query}`, {
          method: "GET",
          headers: { Authorization: `Bearer ${auth}` },
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function saveLimits(payload) {
      if (!token) {
        return { ok: false, status: 401, data: { error: "not_paired" } };
      }
      const auth = token;
      const gen = pairGeneration;
      try {
        const res = await fetch(`${baseUrl}/limits`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${auth}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function fetchLists() {
      if (!token) {
        return { ok: false, status: 401, data: { error: "not_paired" } };
      }
      const auth = token;
      const gen = pairGeneration;
      try {
        const res = await fetch(`${baseUrl}/lists`, {
          method: "GET",
          headers: { Authorization: `Bearer ${auth}` },
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function mutateList(collection, payload) {
      if (!token) {
        return { ok: false, status: 401, data: { error: "not_paired" } };
      }
      const auth = token;
      const gen = pairGeneration;
      try {
        const res = await fetch(`${baseUrl}/lists/${encodeURIComponent(collection)}/mutate`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${auth}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function fetchPatches() {
      const auth = token;
      const gen = pairGeneration;
      if (!auth) return { ok: false, status: 401, data: { error: "unauthorized" } };
      try {
        const res = await fetch(`${baseUrl}/patches`, {
          headers: { Authorization: `Bearer ${auth}` },
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function createMemberCode(member) {
      const auth = token;
      const gen = pairGeneration;
      if (!auth) return { ok: false, status: 401, data: { error: "unauthorized" } };
      try {
        const res = await fetch(`${baseUrl}/members/code`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${auth}` },
          body: JSON.stringify({ member: String(member || "") }),
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function setPatchOwnership(patchId, personal, people) {
      const auth = token;
      const gen = pairGeneration;
      if (!auth) return { ok: false, status: 401, data: { error: "unauthorized" } };
      try {
        const res = await fetch(`${baseUrl}/patches/ownership`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Authorization: `Bearer ${auth}` },
          body: JSON.stringify({
            patch_id: String(patchId || ""),
            personal: Boolean(personal),
            people: Array.isArray(people) ? people.map(String) : [],
          }),
        });
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function memoryRequest(method, path, body) {
      if (!token) return { ok: false, status: 401, data: { error: "unauthorized" } };
      const auth = token;
      const gen = pairGeneration;
      const opts = { method, headers: { Authorization: `Bearer ${auth}` } };
      if (body !== undefined) {
        opts.headers["Content-Type"] = "application/json";
        opts.body = JSON.stringify(body);
      }
      try {
        const res = await fetch(`${baseUrl}${path}`, opts);
        const data = await res.json().catch(() => ({}));
        if (res.status === 401) handleHttpRevocation(auth, gen);
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    function fetchMemory() {
      return memoryRequest("GET", "/memory");
    }

    function deleteFact(factId) {
      return memoryRequest("DELETE", `/facts/${encodeURIComponent(String(factId || ""))}`);
    }

    function decideFactSuggestion(suggestionId, yes) {
      const id = encodeURIComponent(String(suggestionId || ""));
      return memoryRequest("POST", `/memory/suggestions/${id}/decide`, { yes: Boolean(yes) });
    }

    function setMemoryRetention(patchId, mode) {
      return memoryRequest("POST", "/memory/retention", {
        patch_id: String(patchId || ""),
        mode: String(mode || ""),
      });
    }

    function updateMemoryShare(payload) {
      return memoryRequest("POST", `/memory/ex${"port"}`, payload || {});
    }

    function disconnect() {
      shouldReconnect = false;
      clearReconnectTimer();
      if (socket) {
        const previous = socket;
        socket = null;
        previous.close();
      }
      activeGrants.clear();
      latestFamily = null;
      latestPersonal = null;
      setState("offline");
    }

    function signOut() {
      pairGeneration += 1;
      const prev = token;
      token = "";
      const cleared = clearStoredToken(prev, { mustClear: true });
      if (cleared) tokenPersisted = false;
      sentApprovals.clear();
      disconnect();
      if (!cleared) {
        emit({ kind: "error", detail: "storage_clear_failed" });
      }
      return cleared;
    }

    if (typeof globalScope.addEventListener === "function") {
      globalScope.addEventListener("storage", (evt) => {
        if (!evt || (evt.key !== null && evt.key !== TOKEN_STORAGE_KEY)) return;
        const nextVal = evt.newValue ? String(evt.newValue) : "";
        if (!nextVal || (token && nextVal !== token)) {
          pairGeneration += 1;
          token = "";
          sentApprovals.clear();
          disconnect();
        }
      });
    }

    function hasStoredToken() {
      return Boolean(token);
    }

    return {
      pair,
      connect,
      refresh,
      approve,
      stopGrant,
      savePreferences,
      fetchActivity,
      saveLimits,
      fetchLists,
      mutateList,
      fetchPatches,
      createMemberCode,
      setPatchOwnership,
      fetchMemory,
      deleteFact,
      decideFactSuggestion,
      setMemoryRetention,
      updateMemoryShare,
      signOut,
      hasStoredToken,
      disconnect,
      getState: () => state,
    };
  }

  globalScope.HomieClient = { createHomieClient };
})(window);
