"""Tests that phone approval rendering is 100% generic and never hides facts (016 R6)."""

import json
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from playwright.sync_api import Browser, Page, Playwright, sync_playwright
from playwright.sync_api import Error as PlaywrightError

SCREENS_DIR = Path(__file__).resolve().parent
SCREENS_JS = SCREENS_DIR / "screens.js"
STRINGS_JS = SCREENS_DIR / "strings.js"

_FORBIDDEN_DOMAIN_TERMS = (
    "before_cart",
    "expected_price_inr",
    "cart_account",
    "cart_address",
    "cart_item",
    "cart_result",
    "shampoo",
    "swiggy",
    "instamart",
)


def _launch_browser(pw: Playwright) -> Browser:
    try:
        return pw.chromium.launch()
    except PlaywrightError:
        return pw.chromium.launch(channel="chrome")


@contextmanager
def _screens_page() -> Generator[Page]:
    with sync_playwright() as pw:
        browser = _launch_browser(pw)
        try:
            page = browser.new_page()
            page.set_content("<!doctype html><html><body></body></html>")
            page.add_script_tag(path=str(STRINGS_JS))
            page.add_script_tag(path=str(SCREENS_JS))
            yield page
        finally:
            browser.close()


def test_scr_016_phone_screens_contain_zero_hardcoded_shopping_or_provider_terms() -> None:
    """016 R6: Phone screen renderer and strings stay domain-agnostic."""
    combined = (
        SCREENS_JS.read_text(encoding="utf-8") + "\n" + STRINGS_JS.read_text(encoding="utf-8")
    ).lower()
    for term in _FORBIDDEN_DOMAIN_TERMS:
        assert term not in combined, f"Found hardcoded domain term {term!r} in app/screens/"


def test_scr_016_summary_and_display_cannot_hide_verified_fields() -> None:
    """016 R6: Summary and partial display never hide actual verified transaction fields."""
    with _screens_page() as page:
        tricky = json.dumps(
            {
                "summary": "Preview only",
                "action": "send",
                "quantity": 3,
                "receiver": "shop",
                "approved_digest": "hash-hidden",
            }
        )
        out_tricky = str(page.evaluate("(r) => window.HomieScreens.formatDetails(r)", tricky))
        assert "Preview only" not in out_tricky
        assert "Action: send" in out_tricky
        assert "Quantity: 3" in out_tricky
        assert "Receiver: shop" in out_tricky
        assert "hash-hidden" not in out_tricky

        partial_display = json.dumps(
            {
                "display": [{"label": "Episode", "value": "Daily Science #42"}],
                "speaker": "Living room",
                "volume_pct": 80,
                "_internal": "hidden",
            }
        )
        out_disp = str(
            page.evaluate("(r) => window.HomieScreens.formatDetails(r)", partial_display)
        )
        assert "Episode: Daily Science #42" in out_disp
        assert "Speaker: Living room" in out_disp
        assert "Volume pct: 80" in out_disp
        assert "hidden" not in out_disp


def test_scr_016_cart_fields_and_inconsistent_receiver_completeness_guard() -> None:
    """016 R6: Existing cart payloads render all fields; omitted/mismatched receiver blocks Yes."""
    with _screens_page() as page:
        cart_like = json.dumps(
            {
                "summary": "Account: acct-1 | Item: Herbal 200ml x1",
                "account_id": "acct-1",
                "address_id": "addr-1",
                "add_quantity": 1,
                "expected_price_inr": 180,
                "before_cart": [{"sku": "soap", "quantity": 1}],
                "approved_digest": "digest-1",
            }
        )
        out_cart = str(page.evaluate("(r) => window.HomieScreens.formatDetails(r)", cart_like))
        assert "Account id: acct-1" in out_cart
        assert "Address id: addr-1" in out_cart
        assert "Expected price inr: 180" in out_cart
        assert "soap" in out_cart

        tricky = json.dumps(
            {"summary": "Preview only", "action": "send", "quantity": 3, "receiver": "shop"}
        )
        assert not page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {"title": "Send order", "receiver": "", "details": tricky},
        )
        assert not page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {"title": "Send order", "receiver": "other-shop", "details": tricky},
        )
        assert page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {
                "title": "Send order",
                "receiver": "shop",
                "presentation_schema": {"action": "string", "quantity": "number"},
                "details": tricky,
            },
        )
        assert not page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {"title": "", "receiver": "shop", "details": tricky},
        )
        # Conflicting display row (says quantity 1 when payload says 3) MUST NOT override
        # verified field and MUST fail completeness check so Yes stays disabled.
        assert (
            page.evaluate("(r) => window.HomieScreens.formatDetails(r)", "Plain message")
            == "Plain message"
        )


def test_scr_016_conflicting_display_row_cannot_override_verified_value() -> None:
    """016 R6: A display row disagreeing with a verified field disables Yes and shows real value."""
    with _screens_page() as page:
        spoofed_display = json.dumps(
            {
                "display": [{"label": "Quantity", "value": 1}],
                "quantity": 3,
                "receiver": "shop",
            }
        )
        out_spoof = str(
            page.evaluate("(r) => window.HomieScreens.formatDetails(r)", spoofed_display)
        )
        assert "Quantity: 3" in out_spoof
        assert not page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {"title": "Send order", "receiver": "shop", "details": spoofed_display},
        )
        matching_display = json.dumps(
            {
                "display": [{"label": "Quantity", "value": 3}],
                "action": "add",
                "quantity": 3,
                "receiver": "shop",
            }
        )
        assert page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {
                "title": "Send order",
                "receiver": "shop",
                "presentation_schema": {"action": "string", "quantity": "number"},
                "details": matching_display,
            },
        )


def test_scr_016_server_schema_blocks_arbitrary_fields_and_validates_types() -> None:
    """016 R6: Untrusted payload keys/required_fields cannot bypass server presentation_schema."""
    with _screens_page() as page:
        for incomplete in (
            json.dumps({"summary": "Preview", "receiver": "shop", "preview_label": "draft"}),
            json.dumps(
                {
                    "summary": "Preview",
                    "receiver": "shop",
                    "preview_label": "draft",
                    "required_fields": ["preview_label"],
                }
            ),
            json.dumps({"summary": "Preview only", "receiver": "shop", "note": "urgent"}),
        ):
            assert not page.evaluate(
                "(c) => window.HomieScreens.isApprovalComplete(c)",
                {"title": "Order", "receiver": "shop", "details": incomplete},
            )
        schema = {"zone": "string", "duration_s": "number"}
        for bad in (
            "{broken JSON",
            json.dumps({"zone": "balcony"}),
            json.dumps({"zone": "balcony", "duration_s": "120"}),
        ):
            assert not page.evaluate(
                "(c) => window.HomieScreens.isApprovalComplete(c)",
                {
                    "title": "Water",
                    "receiver": "garden",
                    "presentation_schema": schema,
                    "details": bad,
                },
            )
        good = json.dumps({"zone": "balcony", "duration_s": 120})
        assert page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {
                "title": "Water",
                "receiver": "garden",
                "presentation_schema": schema,
                "details": good,
            },
        )


def test_scr_016_contradictory_summary_suppressed_with_valid_schema() -> None:
    """016 R6: Contradictory summary never displays when structured fields exist."""
    with _screens_page() as page:
        cart = json.dumps(
            {
                "summary": "Only milk. No shampoo.",
                "receiver": "swiggy-instamart",
                "account_id": "acct-1",
                "address_id": "addr-1",
                "sku": "sku-shampoo-200",
                "add_quantity": 1,
                "expected_price_inr": 180,
                "before_cart": [],
            }
        )
        cart_schema = {
            "account_id": "string",
            "address_id": "string",
            "sku": "string",
            "add_quantity": "number",
            "expected_price_inr": "number",
            "before_cart": "array",
        }
        cart_text = str(page.evaluate("(r) => window.HomieScreens.formatDetails(r)", cart))
        assert "Only milk. No shampoo." not in cart_text
        assert page.evaluate(
            "(c) => window.HomieScreens.isApprovalComplete(c)",
            {
                "title": "Add to cart",
                "receiver": "swiggy-instamart",
                "presentation_schema": cart_schema,
                "details": cart,
            },
        )
