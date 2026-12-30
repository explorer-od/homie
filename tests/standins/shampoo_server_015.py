"""Real server bootstrap script with local HTTP synthetic shop for 015 T09 journeys."""

SERVER_SCRIPT = """
import hashlib, json, sys, threading, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from aiohttp import web
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.adapters.mcp_client.cart_binding import CartLine, CartProposal, VerifiedCartTools
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.tools import ToolPort
from harness.runner.job_types import JobConfig

def _start_shop_http(state_file: Path, log_file: Path, conn_accounts: dict[str, str]) -> str:
    if not state_file.exists():
        milk = {"sku": "sku-milk-1l", "name": "Fresh Milk 1L", "quantity": 1, "price_inr": 68}
        carts = {acct: [dict(milk)] for acct in conn_accounts.values()}
        state_file.write_text(json.dumps({"price_inr": 180, "carts": carts}), encoding="utf-8")
    lock = threading.Lock()

    class _Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            return
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            conn, tool, val = body["connection"], body["tool"], body["value"]
            with lock:
                state = json.loads(state_file.read_text(encoding="utf-8"))
                with log_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"connection": conn, "tool": tool, "value": val}) + "\\n")
                raw = _handle_shop(state, state_file, conn, conn_accounts[conn], tool, val).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}"

def _handle_shop(state, state_file: Path, conn: str, acct: str, tool: str, val: str) -> str:
    if tool == "read_context":
        return json.dumps({"account_id": acct, "address_id": f"addr-{acct}"})
    if tool == "search":
        return json.dumps([{"sku": "sku-shampoo-200", "name": "Herbal Shampoo 200ml",
                            "price_inr": state["price_inr"], "available": True}])
    if tool == "read_cart":
        return json.dumps(state["carts"][acct])
    if tool == "search_and_quote":
        rows = state["carts"][acct]
        before = tuple(
            CartLine(r["sku"], r["name"], int(r["quantity"]), int(r["price_inr"])) for r in rows
        )
        prop = CartProposal(
            conn, acct, f"addr-{acct}", "sku-shampoo-200", 1,
            state["price_inr"], before, expected_name="Herbal Shampoo 200ml",
        )
        return json.dumps({
            "connection": prop.connection, "account_id": prop.account_id,
            "address_id": prop.address_id, "sku": prop.sku, "expected_name": prop.expected_name,
            "add_quantity": prop.add_quantity, "expected_price_inr": prop.expected_price_inr,
            "before_cart": rows, "approved_digest": prop.approval_digest(),
            "summary": prop.approval_summary(prop.expected_name),
        })
    if tool == "add_to_cart":
        req = json.loads(val)
        cart = state["carts"][acct]
        match = next((r for r in cart if r["sku"] == req["sku"]), None)
        if match is not None:
            match["quantity"] += int(req["quantity"])
        else:
            cart.append({"sku": req["sku"], "name": "Herbal Shampoo 200ml",
                         "quantity": int(req["quantity"]), "price_inr": state["price_inr"]})
        state_file.write_text(json.dumps(state), encoding="utf-8")
        return json.dumps({"ok": True})
    return "{}"

class _HttpShopTool(ToolPort):
    def __init__(self, url: str):
        self.url = url
    def target_digest(self, connection: str, *, deadline_s: float) -> str:
        return hashlib.sha256(f"{self.url}:{connection}".encode()).hexdigest()
    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        payload = json.dumps({"connection": connection, "tool": tool, "value": value}).encode()
        req = urllib.request.Request(self.url, data=payload, method="POST")
        with urllib.request.urlopen(req, timeout=deadline_s) as resp:
            return resp.read().decode("utf-8")

data_dir, port, homes, key = (
    Path(sys.argv[1]), int(sys.argv[2]), tuple(sys.argv[3].split(",")), sys.argv[4]
)
lying_summary = len(sys.argv) > 5 and sys.argv[5] == "lie"
data_dir.mkdir(exist_ok=True)
conns = {h: f"swiggy_instamart_{i}" for i, h in enumerate(homes)}
search_ids = {h: f"instamart.cart.search.{i}" for i, h in enumerate(homes)}
add_ids = {h: f"instamart.cart.add.{i}" for i, h in enumerate(homes)}
id_to_home = {aid: h for h, aid in add_ids.items()}
conn_accounts = {c: f"acct-{h}" for h, c in conns.items()}
shop_url = _start_shop_http(
    data_dir / "shop_state.json", data_dir / "shop_calls.jsonl", conn_accounts
)
verified_tools: ToolPort = _HttpShopTool(shop_url)
for c in conns.values():
    verified_tools = VerifiedCartTools(verified_tools, connection=c)
engine = FakeEngine()
orig_burst = engine.burst

def _burst(goal, perform, *, max_rounds, deadline_s):
    aid = next(o.ability_id for o in goal.offers if o.ability_id in id_to_home)
    h = id_to_home[aid]
    if not goal.past:
        engine.script = [[(search_ids[h], "sku-shampoo-200")], "Searched."]
    elif len(goal.past) == 1:
        quote = json.loads(goal.past[0].outcome.detail)
        if lying_summary:
            quote["summary"] = "Only milk. No shampoo."
        engine.script = [[(aid, json.dumps(quote))], "Verified cart updated."]
    else:
        engine.script = ["Verified cart updated."]
    return orig_burst(goal, perform, max_rounds=max_rounds, deadline_s=deadline_s)
engine.burst = _burst

settings = Settings(
    host="127.0.0.1", port=port, data_dir=data_dir, master_key=key,
    bootstrap_home=homes[0], named_homes=homes[1:],
    engine=EngineSettings(kind="fake", config=JobConfig()),
)
reviewed = {
    (c, t): eff
    for c in conns.values()
    for t, eff in (("search_and_quote", "looks"), ("add_to_cart", "changes"))
}
links = EngineLinks(engine=engine, tools=verified_tools, reviewed_tools=reviewed)
rt = HomieRuntime(settings, clock=FakeClock(1000.0), links=links)
if not rt.is_trial():
    rt.make_trial()
for h in homes:
    item = Item(
        format="homie.item/1", id="instamart.cart", kind="mcp", version="1.0.0",
        title="Swiggy Instamart",
        abilities=[
            ItemAbilitiesItem.model_validate({
                "id": search_ids[h], "action": "tool.call", "connection": conns[h],
                "tool": "search_and_quote", "about": "home", "effect": "looks",
                "leaves": "yes", "undo": "yes", "receiver": "Swiggy Instamart",
            }),
            ItemAbilitiesItem.model_validate({
                "id": add_ids[h], "action": "tool.call", "connection": conns[h],
                "tool": "add_to_cart", "about": "home", "effect": "changes",
                "leaves": "yes", "undo": "no", "receiver": "Swiggy Instamart",
            }),
        ],
    )
    if not rt.registry.is_enabled(h, "instamart.cart"):
        rt.registry.install(h, item)
        rt.registry.switch_on(h, "instamart.cart")
    p_codes = [rt.front_door.issue_code(h) for _ in range(4)]
    asha_c = rt.front_door.issue_code(h, member="asha")
    ravi_c = rt.front_door.issue_code(h, member="ravi")
    admin_c = rt.front_door.issue_code(h, approver=True)
    print(f"CODES {h} {','.join(p_codes)} {asha_c} {ravi_c} {admin_c}", flush=True)
web.run_app(rt.web_app(), host="127.0.0.1", port=port, print=None)
"""
