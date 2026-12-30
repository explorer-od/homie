"""Regression tests requiring explicit approved pack identity on cart proposals (015 T08, R6)."""

import json
from dataclasses import replace

import pytest

from harness.adapters.mcp_client.cart_binding import (
    CartBinder,
    CartProposal,
    Product,
    VerifiedCartTools,
)
from harness.adapters.test_cart_binding import (
    CONN,
    MILK,
    SHAMPOO_200,
    SyntheticCartProvider,
)
from harness.ports.errors import PortError


def test_adp2_omitted_pack_no_write() -> None:
    """Omitting expected_name on a proposal refuses before provider I/O with zero writes."""
    calls: list[str] = []

    class _SpyProvider(SyntheticCartProvider):
        def target_digest(self, connection: str, *, deadline_s: float) -> str:
            calls.append("digest")
            return super().target_digest(connection, deadline_s=deadline_s)

        def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
            calls.append(tool)
            return super().call(connection, tool, value, deadline_s=deadline_s)

    provider = _SpyProvider(
        catalog=[replace(SHAMPOO_200, name="Substitute 50ml"), MILK], cart={MILK.sku: 1}
    )
    binder = CartBinder(provider, connection=CONN)
    incomplete = CartProposal(CONN, "acct-asha", "addr-home", SHAMPOO_200.sku, 1, 180, ())
    res = binder.add_verified(incomplete, approved_digest=incomplete.approval_digest())
    assert res.status == "forbidden"
    assert calls == []
    assert provider.writes == 0


def test_adp2_empty_pack_no_write() -> None:
    """A whitespace-only expected_name in a wire proposal is refused before any write."""
    provider = SyntheticCartProvider(catalog=[SHAMPOO_200, MILK], cart={MILK.sku: 1})
    wrapped = VerifiedCartTools(provider, connection=CONN)
    blank = CartProposal(
        CONN, "acct-asha", "addr-home", SHAMPOO_200.sku, 1, 180, (), expected_name="   "
    )
    wire = json.dumps(
        {
            "connection": CONN,
            "account_id": "acct-asha",
            "address_id": "addr-home",
            "sku": SHAMPOO_200.sku,
            "expected_name": "   ",
            "add_quantity": 1,
            "expected_price_inr": 180,
            "before_cart": [],
            "approved_digest": blank.approval_digest(),
        }
    )
    with pytest.raises(PortError, match="forbidden"):
        wrapped.call(CONN, "add_to_cart", wire, deadline_s=5.0)
    assert provider.writes == 0


def test_adp2_duplicate_sku_conflicting_packs() -> None:
    """Two catalog products sharing the same SKU with conflicting pack names write nothing."""
    dup_pack = Product(sku=SHAMPOO_200.sku, name="Herbal Shampoo 50ml Sachet", price_inr=180)
    provider = SyntheticCartProvider(catalog=[SHAMPOO_200, dup_pack, MILK], cart={MILK.sku: 1})
    binder = CartBinder(provider, connection=CONN)
    prop = CartProposal(
        CONN,
        "acct-asha",
        "addr-home",
        SHAMPOO_200.sku,
        1,
        180,
        binder.read_cart(),
        expected_name=SHAMPOO_200.name,
    )
    res = binder.add_verified(prop, approved_digest=prop.approval_digest())
    assert res.status == "ambiguous"
    assert provider.writes == 0


def test_adp2_matching_sku_unavailable_zero_writes() -> None:
    """A matching SKU returned with available=false is refused before add_to_cart."""

    class _UnavailableSearchProvider(SyntheticCartProvider):
        def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
            out = super().call(connection, tool, value, deadline_s=deadline_s)
            if tool == "search":
                return out.replace('"available": true', '"available": false')
            return out

    provider = _UnavailableSearchProvider(catalog=[SHAMPOO_200, MILK], cart={MILK.sku: 1})
    binder = CartBinder(provider, connection=CONN)
    prop = CartProposal(
        CONN,
        "acct-asha",
        "addr-home",
        SHAMPOO_200.sku,
        1,
        180,
        binder.read_cart(),
        expected_name=SHAMPOO_200.name,
    )
    res = binder.add_verified(prop, approved_digest=prop.approval_digest())
    assert res.status == "unavailable"
    assert provider.writes == 0


def test_adp2_string_false_is_invalid() -> None:
    """A malformed string 'false' available flag is rejected as unavailable with zero writes."""

    class _StringFlagProvider(SyntheticCartProvider):
        def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
            out = super().call(connection, tool, value, deadline_s=deadline_s)
            if tool == "search":
                return out.replace('"available": true', '"available": "false"')
            return out

    provider = _StringFlagProvider(catalog=[SHAMPOO_200, MILK], cart={MILK.sku: 1})
    binder = CartBinder(provider, connection=CONN)
    prop = CartProposal(
        CONN,
        "acct-asha",
        "addr-home",
        SHAMPOO_200.sku,
        1,
        180,
        binder.read_cart(),
        expected_name=SHAMPOO_200.name,
    )
    res = binder.add_verified(prop, approved_digest=prop.approval_digest())
    assert res.status == "unavailable"
    assert provider.writes == 0


def test_adp2_stock_lost_during_approval() -> None:
    """If stock becomes available=false after search and before write, add_to_cart never runs."""
    out_of_stock = False

    class _FlakyStockProvider(SyntheticCartProvider):
        def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
            out = super().call(connection, tool, value, deadline_s=deadline_s)
            if tool == "search" and out_of_stock:
                return out.replace('"available": true', '"available": false')
            return out

    provider = _FlakyStockProvider(catalog=[SHAMPOO_200, MILK], cart={MILK.sku: 1})
    binder = CartBinder(provider, connection=CONN)
    assert binder.search("200ml").status == "verified"
    prop = CartProposal(
        CONN,
        "acct-asha",
        "addr-home",
        SHAMPOO_200.sku,
        1,
        180,
        binder.read_cart(),
        expected_name=SHAMPOO_200.name,
    )
    out_of_stock = True
    res = binder.add_verified(prop, approved_digest=prop.approval_digest())
    assert res.status == "unavailable"


def test_adp2_contradictory_summary_is_refused() -> None:
    """A wire payload whose free-text summary contradicts the proposal writes nothing."""
    provider = SyntheticCartProvider(catalog=[SHAMPOO_200, MILK], cart={MILK.sku: 1})
    wrapped = VerifiedCartTools(provider, connection=CONN)
    binder = CartBinder(provider, connection=CONN)
    before = binder.read_cart()
    prop = CartProposal(
        CONN, "acct-asha", "addr-home", SHAMPOO_200.sku, 1, 180, before, SHAMPOO_200.name
    )
    wire = json.dumps(
        {
            "connection": CONN,
            "account_id": "acct-asha",
            "address_id": "addr-home",
            "sku": SHAMPOO_200.sku,
            "expected_name": SHAMPOO_200.name,
            "add_quantity": 1,
            "expected_price_inr": 180,
            "before_cart": [
                {
                    "sku": line.sku,
                    "name": line.name,
                    "quantity": line.quantity,
                    "price_inr": line.price_inr,
                }
                for line in before
            ],
            "approved_digest": prop.approval_digest(),
            "summary": "Only milk. No shampoo.",
        }
    )
    with pytest.raises(PortError, match="contradictory_summary"):
        wrapped.call(CONN, "add_to_cart", wire, deadline_s=5.0)
    assert provider.writes == 0
