// Phone page client: pairing, WebSocket subprotocol auth, one-shot approvals (CLI-1, CLI-2, R10).
// Token is kept strictly in closure memory; never persisted or placed in a URL.

(function initHomieClient(globalScope) {
  function createHomieClient({
    baseUrl = "",
    onEvent = () => {},
    reconnectDelayMs = 1500,
    maxReconnectFailures = Infinity,
    sessionProbeTimeoutMs = 5000,
  } = {}) {
    let token = "";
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
      token = "";
      sentApprovals.clear();
      latestFamily = null;
      latestPersonal = null;
      consecutiveFailures = 0;
      disconnect();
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
          setState("offline");
          emit({ kind: "error", detail: "revoked" });
          return;
        }
        if (!wasOpen) {
          const gen = pairGeneration;
          const auth = token;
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

    async function fetchActivity(day = "") {
      if (!token) {
        return { ok: false, status: 401, data: { error: "not_paired" } };
      }
      const query = day ? `?day=${encodeURIComponent(day)}` : "";
      try {
        const res = await fetch(`${baseUrl}/activity${query}`, {
          method: "GET",
          headers: { Authorization: `Bearer ${token}` },
        });
        const data = await res.json().catch(() => ({}));
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
    }

    async function saveLimits(payload) {
      if (!token) {
        return { ok: false, status: 401, data: { error: "not_paired" } };
      }
      try {
        const res = await fetch(`${baseUrl}/limits`, {
          method: "POST",
          headers: {
            Authorization: `Bearer ${token}`,
            "Content-Type": "application/json",
          },
          body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        return { ok: res.ok, status: res.status, data };
      } catch {
        return { ok: false, status: 0, data: { error: "network_error" } };
      }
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

    return {
      pair,
      connect,
      refresh,
      approve,
      stopGrant,
      savePreferences,
      fetchActivity,
      saveLimits,
      disconnect,
      getState: () => state,
    };
  }

  globalScope.HomieClient = { createHomieClient };
})(window);
