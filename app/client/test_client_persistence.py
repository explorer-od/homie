"""Node unit tests for phone pairing persistence, compare-and-clear, and storage sync (018 T01)."""

from app.client.test_client import run_client_js


def test_cli1_late_revocation_never_erases_newer_pairing_and_storage_event_disconnects() -> None:
    """Compare-and-clear preserves a newer tab's token; storage removal disconnects tab."""
    res = run_client_js(
        """
        const store = new Map();
        const listeners = {};
        window.localStorage = {
          getItem: (k) => (store.has(k) ? store.get(k) : null),
          setItem: (k, v) => store.set(k, String(v)),
          removeItem: (k) => store.delete(k),
        };
        window.addEventListener = (type, fn) => {
          (listeners[type] ||= []).push(fn);
        };
        const events = [];
        const c = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          onEvent: (e) => events.push(e),
        });
        nextToken = "tok-old";
        await c.pair("111-111");
        c.connect();
        sockets[0]._emit("open");
        // Another tab pairs a newer token into localStorage.
        store.set("homie_phone_token", "tok-new");
        // Late 1008 revocation on old socket must NOT erase tok-new.
        sockets[0]._emit("close", { code: 1008 });
        const keptAfter1008 = store.get("homie_phone_token");
        // Re-pair and open, then another tab clears storage -> disconnects.
        nextToken = "tok-live";
        await c.pair("222-222");
        c.connect();
        sockets[1]._emit("open");
        store.delete("homie_phone_token");
        for (const fn of listeners.storage || []) {
          fn({ key: "homie_phone_token", newValue: null });
        }
        const stateAfterStorageClear = c.getState();
        // HTTP 401 on fetchActivity purges matching stored token.
        nextToken = "tok-http";
        await c.pair("333-333");
        global.fetch = async () => ({ ok: false, status: 401, json: async () => ({}) });
        await c.fetchActivity();
        const clearedAfterHttp401 = store.has("homie_phone_token");
        console.log(JSON.stringify({
          keptAfter1008,
          stateAfterStorageClear,
          clearedAfterHttp401,
        }));
        """
    )
    assert res == {
        "keptAfter1008": "tok-new",
        "stateAfterStorageClear": "offline",
        "clearedAfterHttp401": False,
    }


def test_cli1_repair_with_throwing_remove_item_never_leaves_old_credential() -> None:
    """When removeItem throws during rejected re-pair, a fresh client never sees old token."""
    res = run_client_js(
        """
        const store = new Map();
        let blockSet = false;
        window.localStorage = {
          getItem: (k) => (store.has(k) ? store.get(k) : null),
          setItem: (k, v) => {
            if (blockSet) throw new Error("quota");
            store.set(k, String(v));
          },
          removeItem: () => { throw new Error("blocked"); },
        };
        const events = [];
        const c1 = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          onEvent: (e) => events.push(e),
        });
        nextToken = "tok-old";
        await c1.pair("111-111");
        // Rejected re-pair while removeItem throws: fallback overwrites with empty string.
        global.fetch = async () => ({ ok: false, status: 403, json: async () => ({}) });
        const ok1 = await c1.pair("BAD-CODE");
        const fresh = window.HomieClient.createHomieClient({ baseUrl: "http://127.0.0.1:8080" });
        const freshHasOld = fresh.hasStoredToken();
        // When both removeItem and setItem throw, pair emits storage_clear_failed and aborts.
        store.set("homie_phone_token", "tok-stuck");
        const c2 = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          onEvent: (e) => events.push(e),
        });
        blockSet = true;
        let fetched = false;
        global.fetch = async () => { fetched = true; return { ok: true, json: async () => ({}) }; };
        const ok2 = await c2.pair("222-222");
        const sawClearErr = events.some((e) => e.detail === "storage_clear_failed");
        console.log(JSON.stringify({ ok1, freshHasOld, ok2, fetched, sawClearErr }));
        """
    )
    assert res == {
        "ok1": False,
        "freshHasOld": False,
        "ok2": False,
        "fetched": False,
        "sawClearErr": True,
    }


def test_cli1_sign_out_reports_failure_when_saved_token_was_unreadable_at_startup() -> None:
    """If localStorage threw SecurityError at startup, Sign Out refuses to claim success."""
    res = run_client_js(
        """
        const store = new Map([["homie_phone_token", "tok-saved"]]);
        let blocked = true;
        Object.defineProperty(window, "localStorage", {
          configurable: true,
          get() {
            if (blocked) throw new Error("SecurityError");
            return {
              getItem: (k) => (store.has(k) ? store.get(k) : null),
              setItem: (k, v) => store.set(k, String(v)),
              removeItem: (k) => store.delete(k),
            };
          },
        });
        const events = [];
        const c = window.HomieClient.createHomieClient({
          baseUrl: "http://127.0.0.1:8080",
          onEvent: (e) => events.push(e),
        });
        const cleared = c.signOut();
        const sawErr = events.some((e) => e.detail === "storage_clear_failed");
        blocked = false;
        const stillStored = store.get("homie_phone_token");
        console.log(JSON.stringify({ cleared, sawErr, stillStored }));
        """
    )
    assert res == {
        "cleared": False,
        "sawErr": True,
        "stillStored": "tok-saved",
    }
