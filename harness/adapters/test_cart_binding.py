"""Tests for generic cart binding, pre-write safety checks and reconciliation (015 T08, R6)."""

import hashlib
import json
from dataclasses import dataclass, field
from typing import Literal

import pytest

from harness.adapters.mcp_client.cart_binding import (
    FORBIDDEN_TOOLS,
    CartBinder,
    CartLine,
    CartProposal,
    Product,
    VerifiedCartTools,
)
from harness.ports.errors import PortError, PortTimeoutError
from harness.ports.tools import ToolPort

CONN = "swiggy_instamart"
SHAMPOO_200 = Product(sku="sku-shampoo-200", name="Herbal Shampoo 200ml", price_inr=180)
SHAMPOO_500 = Product(sku="sku-shampoo-500", name="Herbal Shampoo 500ml", price_inr=360)
MILK = Product(sku="sku-milk-1l", name="Fresh Milk 1L", price_inr=68)
OUT_OF_STOCK = Product(sku="sku-soap-oos", name="Mint Soap", price_inr=45, available=False)
TWO = 2
THREE = 3


@dataclass
class SyntheticCartProvider(ToolPort):
    """Test-only synthetic shopping MCP provider for deterministic cart tests."""

    connection: str = CONN
    endpoint: str = "https://synthetic.instamart.local/mcp"
    account_id: str = "acct-asha"
    address_id: str = "addr-home"
    catalog: list[Product] = field(default_factory=list[Product])
    cart: dict[str, int] = field(default_factory=dict[str, int])
    fail_next_write: Literal["none", "timeout_after_write", "timeout_before_write"] = "none"
    fail_next_read_after_write: bool = False
    fail_next_read: bool = False
    writes: int = 0

    def target_digest(self, connection: str, *, deadline_s: float) -> str:
        """Return resolved endpoint digest for ``connection`` or empty."""
        if deadline_s <= 0:
            raise PortTimeoutError("timed out")
        if connection != self.connection:
            return ""
        raw = f"{self.endpoint}\0{self.account_id}\0{self.address_id}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _by_sku(self) -> dict[str, Product]:
        return {p.sku: p for p in self.catalog}

    def _cart_json(self) -> str:
        if self.fail_next_read:
            self.fail_next_read = False
            raise PortTimeoutError("readback timed out")
        by_sku = self._by_sku()
        lines = [
            {"sku": s, "name": by_sku[s].name, "quantity": q, "price_inr": by_sku[s].price_inr}
            for s, q in sorted(self.cart.items())
            if s in by_sku and q > 0
        ]
        return json.dumps(lines)

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Execute a synthetic shopping tool call."""
        if deadline_s <= 0:
            raise PortTimeoutError("timed out")
        if tool in FORBIDDEN_TOOLS:
            raise PermissionError(f"forbidden tool: {tool}")
        if connection != self.connection:
            raise PortError(f"unknown connection: {connection}")
        if tool == "read_context":
            return json.dumps({"account_id": self.account_id, "address_id": self.address_id})
        if tool == "search":
            needle = value.strip().lower()
            rows = [
                {"sku": p.sku, "name": p.name, "price_inr": p.price_inr, "available": p.available}
                for p in self.catalog
                if (needle in p.name.lower() or needle == p.sku.lower()) and p.available
            ]
            return json.dumps(rows)
        if tool == "read_cart":
            return self._cart_json()
        req = json.loads(value)
        sku, qty = str(req["sku"]), int(req["quantity"])
        mode, self.fail_next_write = self.fail_next_write, "none"
        if self.fail_next_read_after_write:
            self.fail_next_read_after_write = False
            self.fail_next_read = True
        if mode == "timeout_before_write":
            raise PortTimeoutError("timeout before write")
        self.writes += 1
        self.cart[sku] = self.cart.get(sku, 0) + qty
        if mode == "timeout_after_write":
            raise PortTimeoutError("timeout after write")
        return json.dumps({"ok": True})


def _provider() -> SyntheticCartProvider:
    return SyntheticCartProvider(
        catalog=[SHAMPOO_200, SHAMPOO_500, MILK, OUT_OF_STOCK], cart={MILK.sku: THREE}
    )


def _proposal(
    binder: CartBinder,
    *,
    sku: str = SHAMPOO_200.sku,
    qty: int = 1,
    price: int = SHAMPOO_200.price_inr,
    expected_name: str = "",
) -> CartProposal:
    names = {p.sku: p.name for p in (SHAMPOO_200, SHAMPOO_500, MILK, OUT_OF_STOCK)}
    return CartProposal(
        connection=CONN,
        account_id="acct-asha",
        address_id="addr-home",
        sku=sku,
        add_quantity=qty,
        expected_price_inr=price,
        before_cart=binder.read_cart(),
        expected_name=expected_name or names.get(sku, sku),
    )


def test_adp2_approved_add_preserves_cart_and_reconciles_uncertain_writes() -> None:
    """Approved add preserves existing items; uncertain writes reconcile without retry."""
    provider = _provider()
    binder = CartBinder(provider, connection=CONN)
    assert binder.search("Shampoo").status == "ambiguous"
    assert binder.search("Mint Soap").status == "unavailable"
    assert binder.search("200ml").status == "verified"

    prop = _proposal(binder)
    res = binder.add_verified(prop, approved_digest=prop.approval_digest())
    assert res.status == "verified"
    assert {line.sku: line.quantity for line in res.cart} == {MILK.sku: THREE, SHAMPOO_200.sku: 1}

    # Concurrent cart modification detected before writing.
    stale = _proposal(binder, sku=SHAMPOO_500.sku, price=SHAMPOO_500.price_inr)
    provider.cart[MILK.sku] = TWO
    assert (
        binder.add_verified(stale, approved_digest=stale.approval_digest()).status == "cart_changed"
    )

    # Timeout after write -> reconciled_added without retry.
    p2 = _proposal(binder, sku=SHAMPOO_500.sku, price=SHAMPOO_500.price_inr)
    provider.fail_next_write = "timeout_after_write"
    assert (
        binder.add_verified(p2, approved_digest=p2.approval_digest()).status == "reconciled_added"
    )

    # Timeout before write -> reconciled_missing.
    p3 = _proposal(binder, sku=SHAMPOO_200.sku, price=SHAMPOO_200.price_inr)
    provider.fail_next_write = "timeout_before_write"
    assert (
        binder.add_verified(p3, approved_digest=p3.approval_digest()).status == "reconciled_missing"
    )

    # Missing connection -> missing_connection.
    unbound = CartBinder(provider, connection="other_shop")
    p_other = CartProposal(
        "other_shop", "acct-asha", "addr-home", SHAMPOO_200.sku, 1, 180, (), SHAMPOO_200.name
    )
    assert unbound.search("Shampoo").status == "missing_connection"
    assert (
        unbound.add_verified(p_other, approved_digest=p_other.approval_digest()).status
        == "missing_connection"
    )


def test_adp2_refuses_price_rise_account_switch_stock_out_negative_qty_and_unapproved() -> None:
    """Refuses price rise, account/address switch, out-of-stock, qty<=0, and missing approval."""
    provider = _provider()
    binder = CartBinder(provider, connection=CONN)

    # 1. Missing or mismatched approval -> forbidden, zero writes.
    p_unapproved = _proposal(binder)
    assert binder.add_verified(p_unapproved).status == "forbidden"
    assert binder.add_verified(p_unapproved, approved_digest="wrong").status == "forbidden"
    assert provider.writes == 0

    # 2. Negative/zero add_quantity -> forbidden, zero writes (milk untouched!).
    p_neg = _proposal(binder, sku=MILK.sku, qty=-THREE, price=MILK.price_inr)
    assert binder.add_verified(p_neg, approved_digest=p_neg.approval_digest()).status == "forbidden"
    assert provider.cart[MILK.sku] == THREE
    assert provider.writes == 0

    # 3. Price rose 180 -> 900 after proposal -> cart_changed, zero writes.
    p_price = _proposal(binder)
    provider.catalog[0] = Product(sku=SHAMPOO_200.sku, name=SHAMPOO_200.name, price_inr=900)
    assert (
        binder.add_verified(p_price, approved_digest=p_price.approval_digest()).status
        == "cart_changed"
    )
    assert provider.writes == 0
    provider.catalog[0] = SHAMPOO_200

    # 4. Account or address switched after proposal -> forbidden, zero writes.
    p_ctx = _proposal(binder)
    provider.account_id = "acct-other"
    assert binder.add_verified(p_ctx, approved_digest=p_ctx.approval_digest()).status == "forbidden"
    assert provider.writes == 0
    provider.account_id = "acct-asha"
    provider.address_id = "addr-office"
    assert binder.add_verified(p_ctx, approved_digest=p_ctx.approval_digest()).status == "forbidden"
    assert provider.writes == 0
    provider.address_id = "addr-home"

    # 5. Product became unavailable after proposal -> unavailable, zero writes.
    p_oos = _proposal(binder)
    provider.catalog[0] = Product(
        sku=SHAMPOO_200.sku, name=SHAMPOO_200.name, price_inr=180, available=False
    )
    assert (
        binder.add_verified(p_oos, approved_digest=p_oos.approval_digest()).status == "unavailable"
    )
    assert provider.writes == 0
    provider.catalog[0] = SHAMPOO_200

    # 6. Write succeeds, readback times out -> returns uncertain (never raises PortTimeoutError).
    p_read_fail = _proposal(binder)
    provider.fail_next_read_after_write = True
    assert (
        binder.add_verified(p_read_fail, approved_digest=p_read_fail.approval_digest()).status
        == "uncertain"
    )
    assert provider.writes == 1


def test_adp2_reconcile_readback_failure_returns_uncertain() -> None:
    """When both write and reconciliation readback time out, returns uncertain."""
    provider = _provider()
    binder = CartBinder(provider, connection=CONN)
    prop = _proposal(binder)
    provider.fail_next_write = "timeout_before_write"
    provider.fail_next_read_after_write = True
    assert binder.add_verified(prop, approved_digest=prop.approval_digest()).status == "uncertain"


def test_adp2_approval_digest_changes_with_the_cart_shown() -> None:
    """An empty cart and a cart holding five TVs produce distinct approval digests (015 R6)."""
    empty = CartProposal(CONN, "acct-asha", "addr-home", SHAMPOO_200.sku, 1, 180, ())
    with_tvs = CartProposal(
        CONN,
        "acct-asha",
        "addr-home",
        SHAMPOO_200.sku,
        1,
        180,
        (CartLine("sku-tv-55", "Smart TV 55", 5, 45000),),
    )
    assert empty.approval_digest() != with_tvs.approval_digest()
    summary = with_tvs.approval_summary("Herbal Shampoo 200ml")
    assert "acct-asha" in summary
    assert "addr-home" in summary
    assert "Rs 180" in summary
    assert "sku-tv-55 x5" in summary
    assert "sku-shampoo-200 x1" in summary


def _wire(prop: CartProposal) -> str:
    return json.dumps(
        {
            "connection": prop.connection,
            "account_id": prop.account_id,
            "address_id": prop.address_id,
            "sku": prop.sku,
            "expected_name": prop.expected_name,
            "add_quantity": prop.add_quantity,
            "expected_price_inr": prop.expected_price_inr,
            "before_cart": [
                {
                    "sku": line.sku,
                    "name": line.name,
                    "quantity": line.quantity,
                    "price_inr": line.price_inr,
                }
                for line in prop.before_cart
            ],
            "approved_digest": prop.approval_digest(),
        }
    )


def test_adp2_verified_cart_tools_enforces_binder_on_real_call() -> None:
    """VerifiedCartTools routes real add_to_cart calls through CartBinder verification."""
    provider = _provider()
    wrapped = VerifiedCartTools(provider, connection=CONN)
    assert wrapped.target_digest(CONN, deadline_s=1.0) == provider.target_digest(
        CONN, deadline_s=1.0
    )
    assert "acct-asha" in wrapped.call(CONN, "read_context", "{}", deadline_s=1.0)

    binder = CartBinder(provider, connection=CONN)
    out = json.loads(wrapped.call(CONN, "add_to_cart", _wire(_proposal(binder)), deadline_s=5.0))
    assert out["status"] == "verified"
    assert any(row["sku"] == SHAMPOO_200.sku for row in out["cart"])

    prop2 = _proposal(binder)
    provider.catalog[0] = Product(SHAMPOO_200.sku, SHAMPOO_200.name, 220, available=True)
    with pytest.raises(PortError, match="cart_changed"):
        wrapped.call(CONN, "add_to_cart", _wire(prop2), deadline_s=5.0)


def test_adp2_wrong_connection_makes_zero_provider_calls() -> None:
    """A proposal for a different connection is refused before any provider I/O."""
    calls: list[str] = []

    class _CountingProvider(SyntheticCartProvider):
        def target_digest(self, connection: str, *, deadline_s: float) -> str:
            calls.append(f"digest:{connection}")
            return super().target_digest(connection, deadline_s=deadline_s)

        def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
            calls.append(f"{tool}:{connection}")
            return super().call(connection, tool, value, deadline_s=deadline_s)

    provider = _CountingProvider(catalog=[SHAMPOO_200, MILK], cart={MILK.sku: 1})
    binder = CartBinder(provider, connection=CONN)
    other = CartProposal("other_shop", "acct-asha", "addr-home", SHAMPOO_200.sku, 1, 180, ())
    res = binder.add_verified(other, approved_digest=other.approval_digest())
    assert res.status == "forbidden"
    assert calls == []
    assert provider.writes == 0


def test_adp2_same_sku_changed_pack_is_refused() -> None:
    """Same SKU and price with a changed pack/name is refused before writing."""
    provider = _provider()
    wrapped = VerifiedCartTools(provider, connection=CONN)
    binder = CartBinder(provider, connection=CONN)
    prop = _proposal(binder)
    digest_payload = json.dumps(
        {
            "connection": prop.connection,
            "account_id": prop.account_id,
            "address_id": prop.address_id,
            "sku": prop.sku,
            "expected_name": SHAMPOO_200.name,
            "add_quantity": prop.add_quantity,
            "expected_price_inr": prop.expected_price_inr,
            "before_cart": [
                [line.sku, line.name, line.quantity, line.price_inr] for line in prop.before_cart
            ],
        },
        sort_keys=True,
    )
    wire_obj = json.loads(_wire(prop))
    wire_obj["expected_name"] = SHAMPOO_200.name
    wire_obj["approved_digest"] = hashlib.sha256(digest_payload.encode("utf-8")).hexdigest()
    # Catalog keeps same SKU and price (180), but swaps pack from 200ml to 100ml Trial.
    provider.catalog[0] = Product(
        SHAMPOO_200.sku, "Herbal Shampoo 100ml Trial", 180, available=True
    )
    with pytest.raises(PortError, match="cart_changed"):
        wrapped.call(CONN, "add_to_cart", json.dumps(wire_obj), deadline_s=5.0)
    assert provider.writes == 0


def test_adp2_changed_line_same_qty_is_not_verified() -> None:
    """Readback that alters a line's name or price at the same quantity is not 'verified'."""

    class _SubstituteProvider(SyntheticCartProvider):
        def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
            out = super().call(connection, tool, value, deadline_s=deadline_s)
            if tool == "add_to_cart":
                self.catalog[0] = Product(SHAMPOO_200.sku, "Wrong Substitute 200ml", 180)
            return out

    provider = _SubstituteProvider(
        catalog=[SHAMPOO_200, SHAMPOO_500, MILK, OUT_OF_STOCK], cart={MILK.sku: THREE}
    )
    binder = CartBinder(provider, connection=CONN)
    prop = _proposal(binder)
    res = binder.add_verified(prop, approved_digest=prop.approval_digest())
    assert res.status == "cart_changed"


def test_adp2_exhausted_deadline_makes_zero_calls() -> None:
    """An exhausted deadline_s=0.0 stops before any provider I/O."""
    provider = _provider()
    wrapped = VerifiedCartTools(provider, connection=CONN)
    binder = CartBinder(provider, connection=CONN)
    prop = _proposal(binder)
    with pytest.raises(PortTimeoutError):
        wrapped.call(CONN, "add_to_cart", _wire(prop), deadline_s=0.0)
    assert provider.writes == 0
