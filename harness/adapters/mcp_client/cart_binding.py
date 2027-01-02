"""Generic add-to-cart binder with pre-write verification, approval binding and reconciliation."""

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Literal

from harness.ports.errors import PortError, PortTimeoutError
from harness.ports.tools import ToolPort

CartOutcomeStatus = Literal[
    "verified",
    "ambiguous",
    "unavailable",
    "cart_changed",
    "reconciled_added",
    "reconciled_missing",
    "uncertain",
    "forbidden",
    "missing_connection",
]
FORBIDDEN_TOOLS = frozenset({"place_order", "checkout", "pay", "payment"})


@dataclass(frozen=True)
class Product:
    """One catalog product returned by a shopping provider."""

    sku: str
    name: str
    price_inr: int
    available: bool = True


@dataclass(frozen=True)
class CartLine:
    """One line currently in a shopping cart."""

    sku: str
    name: str
    quantity: int
    price_inr: int


@dataclass(frozen=True)
class CartProposal:
    """Verified cart change proposed for private phone approval before writing."""

    connection: str
    account_id: str
    address_id: str
    sku: str
    add_quantity: int
    expected_price_inr: int
    before_cart: tuple[CartLine, ...]
    expected_name: str = ""

    def approval_digest(self) -> str:
        """Compute the exact digest covering account, address, item, pack, price and cart."""
        body: dict[str, object] = {
            "connection": self.connection,
            "account_id": self.account_id,
            "address_id": self.address_id,
            "sku": self.sku,
            "expected_name": self.expected_name.strip(),
            "add_quantity": self.add_quantity,
            "expected_price_inr": self.expected_price_inr,
            "before_cart": [
                [line.sku, line.name, line.quantity, line.price_inr] for line in self.before_cart
            ],
        }
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()

    def approval_summary(self, product_name: str = "") -> str:
        """Human-readable summary of account, address, item, price and resulting cart (R6)."""
        label = product_name or self.expected_name or self.sku
        after_qty: dict[str, int] = {line.sku: line.quantity for line in self.before_cart}
        after_qty[self.sku] = after_qty.get(self.sku, 0) + self.add_quantity
        cart_desc = ", ".join(f"{sku} x{qty}" for sku, qty in sorted(after_qty.items()))
        return (
            f"Account: {self.account_id} | Address: {self.address_id} | "
            f"Item: {label} x{self.add_quantity} @ Rs {self.expected_price_inr} | "
            f"Resulting cart: {cart_desc}"
        )


@dataclass(frozen=True)
class CartResult:
    """Outcome of a search, add-to-cart, or readback reconciliation."""

    status: CartOutcomeStatus
    cart: tuple[CartLine, ...] = ()
    candidates: tuple[Product, ...] = ()
    detail: str = ""


def _left(end: float) -> float:
    rem = end - time.monotonic()
    if rem <= 0:
        raise PortTimeoutError("cart deadline exceeded")
    return rem


def _parse_cart(raw: str) -> tuple[CartLine, ...]:
    items: list[dict[str, object]] = json.loads(raw)
    return tuple(
        CartLine(
            sku=str(row["sku"]),
            name=str(row["name"]),
            quantity=int(str(row["quantity"])),
            price_inr=int(str(row["price_inr"])),
        )
        for row in items
    )


def _sorted_lines(lines: tuple[CartLine, ...]) -> tuple[CartLine, ...]:
    return tuple(
        sorted(lines, key=lambda line: (line.sku, line.name, line.price_inr, line.quantity))
    )


def _expected_after(proposal: CartProposal, product: Product) -> tuple[CartLine, ...]:
    by_sku = {line.sku: line for line in proposal.before_cart}
    prior = by_sku.get(proposal.sku)
    qty = (prior.quantity if prior is not None else 0) + proposal.add_quantity
    by_sku[proposal.sku] = CartLine(
        sku=proposal.sku,
        name=product.name,
        quantity=qty,
        price_inr=proposal.expected_price_inr,
    )
    return _sorted_lines(tuple(by_sku.values()))


class CartBinder:
    """Generic provider-agnostic add-to-cart binder with strict pre-write checks (R6)."""

    def __init__(self, tools: ToolPort, *, connection: str) -> None:
        self._tools = tools
        self._connection = connection

    def _connected(self, end: float) -> bool:
        return bool(self._tools.target_digest(self._connection, deadline_s=_left(end)))

    def _search_products(self, query: str, end: float) -> tuple[Product, ...]:
        raw = self._tools.call(self._connection, "search", query, deadline_s=_left(end))
        rows: list[dict[str, object]] = json.loads(raw)
        return tuple(
            Product(
                sku=str(r["sku"]),
                name=str(r["name"]),
                price_inr=int(str(r["price_inr"])),
                available=r.get("available") is True,
            )
            for r in rows
        )

    def search(self, query: str, *, deadline_s: float = 5.0) -> CartResult:
        """Search products; multiple matches return 'ambiguous', none return 'unavailable'."""
        end = time.monotonic() + deadline_s
        if not self._connected(end):
            return CartResult("missing_connection")
        products = self._search_products(query, end)
        if not products:
            return CartResult("unavailable")
        if len(products) > 1:
            return CartResult("ambiguous", candidates=products)
        return CartResult("verified", candidates=products)

    def _read_cart_until(self, end: float) -> tuple[CartLine, ...]:
        raw = self._tools.call(self._connection, "read_cart", "{}", deadline_s=_left(end))
        return _parse_cart(raw)

    def read_cart(self, *, deadline_s: float = 5.0) -> tuple[CartLine, ...]:
        """Read the current cart lines from the provider."""
        return self._read_cart_until(time.monotonic() + deadline_s)

    def _check_context(
        self, proposal: CartProposal, end: float
    ) -> tuple[CartResult | None, Product | None]:
        ctx: dict[str, object] = json.loads(
            self._tools.call(self._connection, "read_context", "{}", deadline_s=_left(end))
        )
        if (
            ctx.get("account_id") != proposal.account_id
            or ctx.get("address_id") != proposal.address_id
        ):
            return CartResult("forbidden"), None
        matches = [p for p in self._search_products(proposal.sku, end) if p.sku == proposal.sku]
        if not matches:
            return CartResult("unavailable"), None
        if len(matches) > 1:
            return CartResult("ambiguous", candidates=tuple(matches)), None
        found = matches[0]
        if not found.available:
            return CartResult("unavailable"), None
        if found.price_inr != proposal.expected_price_inr or (
            found.name != proposal.expected_name.strip()
        ):
            return CartResult("cart_changed"), None
        return None, found

    def _preflight(
        self, proposal: CartProposal, approved_digest: str, end: float
    ) -> tuple[CartResult | None, Product | None]:
        """Verify connection, pack identity, approval, quantity, account, stock, price and cart."""
        if (
            proposal.connection != self._connection
            or not proposal.expected_name.strip()
            or proposal.add_quantity <= 0
            or approved_digest != proposal.approval_digest()
        ):
            return CartResult("forbidden"), None
        if not self._connected(end):
            return CartResult("missing_connection"), None
        ctx_err, product = self._check_context(proposal, end)
        if ctx_err is not None or product is None:
            return ctx_err, None
        live_before = self._read_cart_until(end)
        if live_before != proposal.before_cart:
            return CartResult("cart_changed", cart=live_before), None
        return None, product

    def add_verified(
        self, proposal: CartProposal, *, approved_digest: str = "", deadline_s: float = 5.0
    ) -> CartResult:
        """Verify approval, price, pack, account/address, stock and cart before add-to-cart."""
        end = time.monotonic() + deadline_s
        blocked, product = self._preflight(proposal, approved_digest, end)
        if blocked is not None or product is None:
            return blocked or CartResult("forbidden")
        payload = json.dumps({"sku": proposal.sku, "quantity": proposal.add_quantity})
        expected = _expected_after(proposal, product)
        try:
            self._tools.call(self._connection, "add_to_cart", payload, deadline_s=_left(end))
        except PortError:
            return self._reconcile(expected, end)
        try:
            after = self._read_cart_until(end)
        except PortError:
            return CartResult("uncertain")
        ok = _sorted_lines(after) == expected
        return CartResult("verified" if ok else "cart_changed", cart=after)

    def _reconcile(self, expected: tuple[CartLine, ...], end: float) -> CartResult:
        """Reconcile an uncertain write by reading back the live cart without re-sending."""
        try:
            after = self._read_cart_until(end)
        except PortError:
            return CartResult("uncertain")
        if _sorted_lines(after) == expected:
            return CartResult("reconciled_added", cart=after)
        return CartResult("reconciled_missing", cart=after)


def _proposal_from_wire(connection: str, raw: str) -> tuple[CartProposal, str]:
    data: dict[str, object] = json.loads(raw)
    raw_before = data.get("before_cart", [])
    before = _parse_cart(json.dumps(raw_before))
    proposal = CartProposal(
        connection=str(data.get("connection", connection)),
        account_id=str(data["account_id"]),
        address_id=str(data["address_id"]),
        sku=str(data["sku"]),
        add_quantity=int(str(data["add_quantity"])),
        expected_price_inr=int(str(data["expected_price_inr"])),
        before_cart=before,
        expected_name=str(data.get("expected_name", "")),
    )
    summary = str(data.get("summary", ""))
    if summary and summary != proposal.approval_summary(proposal.expected_name):
        raise PortError("cart_write_blocked:contradictory_summary")
    return proposal, str(data.get("approved_digest", ""))


class VerifiedCartTools(ToolPort):
    """ToolPort wrapper that routes real add_to_cart calls through CartBinder verification."""

    def __init__(self, inner: ToolPort, *, connection: str) -> None:
        self._inner = inner
        self._connection = connection
        self._binder = CartBinder(inner, connection=connection)

    def target_digest(self, connection: str, *, deadline_s: float) -> str:
        """Delegate verified target digest lookup to the wrapped ToolPort."""
        return self._inner.target_digest(connection, deadline_s=deadline_s)

    def call(self, connection: str, tool: str, value: str, *, deadline_s: float) -> str:
        """Enforce CartBinder pre-write and readback checks on every add_to_cart call."""
        if connection == self._connection and tool == "add_to_cart":
            proposal, approved_digest = _proposal_from_wire(connection, value)
            result = self._binder.add_verified(
                proposal, approved_digest=approved_digest, deadline_s=deadline_s
            )
            if result.status not in ("verified", "reconciled_added"):
                raise PortError(f"cart_write_blocked:{result.status}")
            return json.dumps(
                {
                    "status": result.status,
                    "cart": [
                        {
                            "sku": line.sku,
                            "name": line.name,
                            "quantity": line.quantity,
                            "price_inr": line.price_inr,
                        }
                        for line in result.cart
                    ],
                }
            )
        return self._inner.call(connection, tool, value, deadline_s=deadline_s)
