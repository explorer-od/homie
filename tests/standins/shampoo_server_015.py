"""Real server bootstrap script with real McpTools + MCPServer for 015 T09 journeys."""

SERVER_SCRIPT = """
import json, re, sys, threading
from pathlib import Path
from aiohttp import web
from mcp.server.mcpserver import MCPServer
from contracts.generated.homie_item_1 import Item, ItemAbilitiesItem
from harness.adapters.mcp_client.cart_binding import CartLine, CartProposal, VerifiedCartTools
from harness.adapters.mcp_client.client import McpTools
from harness.app.runtime import HomieRuntime
from harness.app.settings import EngineSettings, Settings
from harness.app.wiring import EngineLinks
from harness.ports.clock import FakeClock
from harness.ports.engine import FakeEngine
from harness.ports.tools import ToolPort
from harness.runner.job_types import JobConfig

def _init_state(state_file: Path, conn_accounts: dict[str, str]) -> None:
    if not state_file.exists():
        milk = {"sku": "sku-milk-1l", "name": "Fresh Milk 1L", "quantity": 1, "price_inr": 68}
        carts = {acct: [dict(milk)] for acct in conn_accounts.values()}
        state_file.write_text(json.dumps({"price_inr": 180, "carts": carts}), encoding="utf-8")

def _handle_shop(state, state_file: Path, conn: str, acct: str, tool: str, val: str) -> str:
    if tool == "read_context":
        return json.dumps({"account_id": acct, "address_id": f"addr-{acct}"})
    if tool == "search":
        return json.dumps([
            {"sku": "sku-shampoo-200", "name": "Herbal Shampoo 200ml",
             "price_inr": state["price_inr"], "available": True},
            {"sku": "sku-shampoo-400", "name": "Herbal Shampoo 400ml",
             "price_inr": 320, "available": True},
        ])
    if tool == "read_cart":
        return json.dumps(state["carts"][acct])
    if tool == "search_and_quote":
        low = re.sub(r"(?<=\\d)[,_\\s]+(?=\\d)", "", val.lower())
        has_200 = bool(re.search(r"(?<![\\d.])200\\s*ml\\b", low))
        has_400 = bool(re.search(r"(?<![\\d.])400\\s*ml\\b", low))
        if has_200 == has_400:
            return json.dumps({"ambiguous": True, "options": ["200ml", "400ml"]})
        is_400 = has_400
        sku = "sku-shampoo-400" if is_400 else "sku-shampoo-200"
        name = "Herbal Shampoo 400ml" if is_400 else "Herbal Shampoo 200ml"
        price = 320 if is_400 else state["price_inr"]
        rows = state["carts"][acct]
        before = tuple(
            CartLine(r["sku"], r["name"], int(r["quantity"]), int(r["price_inr"])) for r in rows
        )
        prop = CartProposal(
            conn, acct, f"addr-{acct}", sku, 1, price, before, expected_name=name,
        )
        after_map = {r["sku"]: int(r["quantity"]) for r in rows}
        after_map[prop.sku] = after_map.get(prop.sku, 0) + prop.add_quantity
        after_txt = ", ".join(f"{k} x{q}" for k, q in sorted(after_map.items()))
        return json.dumps({
            "connection": prop.connection, "account_id": prop.account_id,
            "address_id": prop.address_id, "sku": prop.sku, "expected_name": prop.expected_name,
            "add_quantity": prop.add_quantity, "expected_price_inr": prop.expected_price_inr,
            "before_cart": rows, "approved_digest": prop.approval_digest(),
            "display": [
                {"label": "Price", "value": f"Rs {prop.expected_price_inr}"},
                {"label": "Resulting cart", "value": after_txt},
            ],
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

def _build_mcp_server(
    conn: str, acct: str, state_file: Path, log_file: Path, lock: threading.Lock
) -> MCPServer:
    srv = MCPServer(conn, log_level="CRITICAL")

    def _run(tool_name: str, value: str) -> str:
        with lock:
            state = json.loads(state_file.read_text(encoding="utf-8"))
            with log_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "transport": "mcp", "connection": conn, "tool": tool_name, "value": value
                }) + "\\n")
            return _handle_shop(state, state_file, conn, acct, tool_name, value)

    @srv.tool()
    def read_context(value: str) -> str:
        return _run("read_context", value)

    @srv.tool()
    def search(value: str) -> str:
        return _run("search", value)

    @srv.tool()
    def read_cart(value: str) -> str:
        return _run("read_cart", value)

    @srv.tool()
    def search_and_quote(value: str) -> str:
        return _run("search_and_quote", value)

    @srv.tool()
    def add_to_cart(value: str) -> str:
        return _run("add_to_cart", value)

    return srv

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
state_file, log_file = data_dir / "shop_state.json", data_dir / "shop_calls.jsonl"
_init_state(state_file, conn_accounts)
lock = threading.Lock()
servers = {
    c: _build_mcp_server(c, acct, state_file, log_file, lock) for c, acct in conn_accounts.items()
}
verified_tools: ToolPort = McpTools(servers)
for c in conns.values():
    verified_tools = VerifiedCartTools(verified_tools, connection=c)
engine = FakeEngine()
orig_burst = engine.burst

def _burst(goal, perform, *, max_rounds, deadline_s):
    aid = next(o.ability_id for o in goal.offers if o.ability_id in id_to_home)
    h = id_to_home[aid]
    if not goal.past:
        engine.script = [[(search_ids[h], goal.text)], "Searched."]
    elif len(goal.past) == 1:
        quote = json.loads(goal.past[0].outcome.detail)
        if quote.get("ambiguous"):
            engine.script = ["Which pack of Herbal Shampoo: 200ml or 400ml?"]
        else:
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
orig_pair = rt.web_door.pair
nightstand_by_home: dict[str, str] = {}
def _pair_with_owner(pair_msg, source):
    patch_id, token = orig_pair(pair_msg, source)
    caller = rt.front_door.verify(token)
    if pair_msg.label == "nightstand":
        nightstand_by_home[caller.home_id] = patch_id
    elif caller.person == "ravi" and caller.home_id in nightstand_by_home:
        rt.front_door.set_ownership(
            caller.home_id, nightstand_by_home[caller.home_id], ("ravi",), personal=True
        )
    return patch_id, token
rt.web_door.pair = _pair_with_owner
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
                "presentation_schema": {
                    "account_id": "string",
                    "address_id": "string",
                    "sku": "string",
                    "add_quantity": "number",
                    "expected_price_inr": "number",
                    "before_cart": "array",
                },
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
