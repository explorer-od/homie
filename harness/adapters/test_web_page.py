"""Phone page serving, origin/Host rules, CSP and WebSocket subprotocol auth (006 T06, ADP-2)."""

import asyncio
from http import HTTPStatus
from pathlib import Path
from typing import Any

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer, make_mocked_request

from contracts.generated.homie_answer_1 import Answer
from contracts.generated.homie_request_1 import Request
from harness.adapters.web.http_server import (
    HTTP_UNAUTHORIZED,
    HttpAuthError,
    WebCallbacks,
    build_web_app,
)
from harness.adapters.web.page_files import origin_middleware

EXPECTED_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
SAMPLE_AUTH = "-".join(("tok", "sample", "0001"))


def _callbacks(seen_tokens: list[str], valid_token: str = SAMPLE_AUTH) -> WebCallbacks:
    def verify(token: str, _source: str) -> object:
        seen_tokens.append(token)
        if token != valid_token:
            raise HttpAuthError(HTTP_UNAUTHORIZED, "unauthorized")
        return {"caller": "phone-1"}

    return WebCallbacks(
        pair=lambda _p, _s: ("patch-1", valid_token),
        verify=verify,
        on_hello=lambda c, _h: c,
        on_request=lambda _c, r: Answer(
            format="homie.answer/1", request_id=r.request_id, status="done", shown="ok"
        ),
        on_stop=lambda: None,
        on_approval=lambda _c, a: Answer(
            format="homie.answer/1", request_id=a.approval_id, status="done", shown="yes"
        ),
        waiting=lambda _c: [],
    )


def _page_dir(tmp_path: Path) -> Path:
    root = tmp_path / "page"
    root.mkdir()
    (root / "index.html").write_text("<!doctype html><h1>Homie</h1>", encoding="utf-8")
    (root / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (root / "style.css").write_text("body { font-size: 18px; }", encoding="utf-8")
    outside = tmp_path / "secret.txt"
    outside.write_text("TOP_SECRET_DATA", encoding="utf-8")
    (root / "escape.js").symlink_to(outside)
    return root


def test_adp2_phone_page_served_with_strict_csp_and_traversal_refused(tmp_path: Path) -> None:
    page = _page_dir(tmp_path)
    app = build_web_app(_callbacks([]), page_dir=page)

    async def run() -> None:
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/")
            assert resp.status == HTTPStatus.OK
            assert resp.headers["Content-Security-Policy"] == EXPECTED_CSP
            assert resp.headers["X-Content-Type-Options"] == "nosniff"
            assert resp.headers["Cache-Control"] == "no-store"
            assert resp.headers["Referrer-Policy"] == "no-referrer"
            assert "Homie" in await resp.text()

            js = await client.get("/app.js")
            assert js.status == HTTPStatus.OK
            assert "javascript" in js.headers["Content-Type"]
            assert js.headers["Content-Security-Policy"] == EXPECTED_CSP

            css = await client.get("/style.css")
            assert css.status == HTTPStatus.OK
            assert "text/css" in css.headers["Content-Type"]

            for bad in ("/missing.js", "/../secret.txt", "/escape.js"):
                bad_resp = await client.get(bad)
                assert bad_resp.status == HTTPStatus.NOT_FOUND
                assert "TOP_SECRET_DATA" not in await bad_resp.text()

    asyncio.run(run())


def test_adp2_origin_and_host_rules_refuse_foreign_sites_and_allow_devices(tmp_path: Path) -> None:
    page = _page_dir(tmp_path)

    async def run() -> None:
        app = build_web_app(
            _callbacks([]), page_dir=page, allowed_hosts=frozenset({"homie.local:8080"})
        )
        async with TestClient(TestServer(app)) as client:
            assert (
                await client.get("/health", headers={"Host": "evil.example"})
            ).status == HTTPStatus.FORBIDDEN
            assert (
                await client.get("/health", headers={"Host": "homie.local:8080"})
            ).status == HTTPStatus.OK

        app3 = build_web_app(_callbacks([]), page_dir=page)
        async with TestClient(TestServer(app3)) as client3:
            good_origin = f"http://127.0.0.1:{client3.port}"
            assert (
                await client3.get("/", headers={"Origin": "https://evil.example"})
            ).status == HTTPStatus.FORBIDDEN
            assert (
                await client3.post(
                    "/pair",
                    json={
                        "format": "homie.pair/1",
                        "code": "PAIR-0001",
                        "label": "p",
                        "parts": ["screen"],
                    },
                    headers={"Origin": "https://evil.example"},
                )
            ).status == HTTPStatus.FORBIDDEN
            assert (await client3.get("/", headers={"Origin": good_origin})).status == HTTPStatus.OK
            pair_ok = await client3.post(
                "/pair",
                json={
                    "format": "homie.pair/1",
                    "code": "PAIR-0001",
                    "label": "p",
                    "parts": ["screen"],
                },
            )
            assert pair_ok.status == HTTPStatus.OK

    asyncio.run(run())


def test_adp2_ws_subprotocol_reads_token_and_answers_homie_v1_only(tmp_path: Path) -> None:
    seen: list[str] = []
    app = build_web_app(_callbacks(seen), page_dir=_page_dir(tmp_path))

    async def run() -> None:
        async with TestClient(TestServer(app)) as client:
            origin = f"http://127.0.0.1:{client.port}"
            async with client.ws_connect(
                "/ws",
                protocols=("homie.v1", f"homie.token.{SAMPLE_AUTH}"),
                headers={"Origin": origin},
            ) as ws:
                assert ws.protocol == "homie.v1"
                await ws.send_json(
                    Request(
                        format="homie.request/1",
                        request_id="req-1",
                        text="hi",
                        held=True,
                    ).model_dump()
                )
                reply: dict[str, Any] = await ws.receive_json()
                assert reply["status"] == "done"
            assert SAMPLE_AUTH in seen

            # Missing homie.v1, wrong token, or foreign origin refused without leaking token.
            for headers in (
                {"Sec-WebSocket-Protocol": f"homie.token.{SAMPLE_AUTH}"},
                {"Sec-WebSocket-Protocol": "homie.v1, homie.token.wrong-tok"},
                {"Sec-WebSocket-Protocol": "homie.v1, homie.token."},
            ):
                bad = await client.get("/ws", headers=headers)
                assert bad.status == HTTP_UNAUTHORIZED
                assert SAMPLE_AUTH not in await bad.text()
                assert "wrong-tok" not in await bad.text()

            foreign = await client.get(
                "/ws",
                headers={
                    "Origin": "https://evil.example",
                    "Sec-WebSocket-Protocol": f"homie.v1, homie.token.{SAMPLE_AUTH}",
                },
            )
            assert foreign.status == HTTPStatus.FORBIDDEN
            assert SAMPLE_AUTH not in await foreign.text()

    asyncio.run(run())


def test_adp2_default_hosts_reject_matching_foreign_origin(tmp_path: Path) -> None:
    """Default build_web_app rejects foreign Host with matching Origin or no Origin."""
    app = build_web_app(_callbacks([]), page_dir=_page_dir(tmp_path))

    async def run() -> None:
        async with TestClient(TestServer(app)) as client:
            matching_foreign = await client.get(
                "/health",
                headers={"Host": "other.invalid", "Origin": "http://other.invalid"},
            )
            assert matching_foreign.status == HTTPStatus.FORBIDDEN
            no_origin_foreign = await client.get("/health", headers={"Host": "other.invalid"})
            assert no_origin_foreign.status == HTTPStatus.FORBIDDEN
            allowed_device = await client.get("/health")
            assert allowed_device.status == HTTPStatus.OK
            allowed_origin = await client.get(
                "/health", headers={"Origin": f"http://127.0.0.1:{client.port}"}
            )
            assert allowed_origin.status == HTTPStatus.OK
        # Isolated default middleware with no listening socket also refuses foreign Host + Origin.
        isolated = origin_middleware(frozenset())

        class _NoSocket:
            def get_extra_info(self, _name: str) -> None:
                return None

        req = make_mocked_request(
            "GET",
            "/health",
            headers={"Host": "other.invalid", "Origin": "http://other.invalid"},
            transport=_NoSocket(),
        )

        async def ok_handler(_r: web.Request) -> web.StreamResponse:
            return web.Response(text="ok")

        assert (await isolated(req, ok_handler)).status == HTTPStatus.FORBIDDEN

    asyncio.run(run())


def test_adp2_port_forwarded_loopback_and_no_page_dir() -> None:
    """Default host guard allows port-forwarded loopback; omitting page_dir skips page routes."""
    app = build_web_app(_callbacks([]))

    async def run() -> None:
        async with TestClient(TestServer(app)) as client:
            forwarded = await client.get("/health", headers={"Host": "127.0.0.1:32768"})
            assert forwarded.status == HTTPStatus.OK
            no_page = await client.get("/")
            assert no_page.status == HTTPStatus.NOT_FOUND

    asyncio.run(run())


def test_adp2_live_push_skips_revoked_peer() -> None:
    """A revoked peer connected over WebSocket is skipped during live push without error."""
    revoked = "-".join(("tok", "revoked", "0002"))
    active = {SAMPLE_AUTH, revoked}

    def verify(token: str, _source: str) -> object:
        if token not in active:
            raise HttpAuthError(HTTP_UNAUTHORIZED, "unauthorized")
        return {"token": token}

    cb = WebCallbacks(
        pair=lambda _p, _s: ("patch-1", SAMPLE_AUTH),
        verify=verify,
        on_hello=lambda c, _h: c,
        on_request=lambda _c, r: Answer(
            format="homie.answer/1", request_id=r.request_id, status="done", shown="ok"
        ),
        on_stop=lambda: None,
        on_approval=lambda _c, a: Answer(
            format="homie.answer/1", request_id=a.approval_id, status="done", shown="yes"
        ),
        waiting=lambda _c: [],
    )
    app = build_web_app(cb)

    async def run() -> None:
        async with TestClient(TestServer(app)) as client:
            h_live = {"Authorization": f"Bearer {SAMPLE_AUTH}"}
            h_rev = {"Authorization": f"Bearer {revoked}"}
            async with (
                client.ws_connect("/ws", headers=h_rev),
                client.ws_connect("/ws", headers=h_live) as ws_live,
            ):
                active.remove(revoked)
                req = Request(
                    format="homie.request/1",
                    request_id="req-live-1",
                    text="ping",
                    language="en",
                    held=True,
                )
                await ws_live.send_str(req.model_dump_json())
                reply = Answer.model_validate_json(await ws_live.receive_str())
                assert reply.request_id == "req-live-1"
                assert reply.status == "done"

    asyncio.run(run())


def test_adp2_serves_sibling_client_js(tmp_path: Path) -> None:
    """When root lacks client.js, serve_page_file falls back to sibling client/client.js."""
    screens = tmp_path / "screens"
    client_dir = tmp_path / "client"
    screens.mkdir()
    client_dir.mkdir()
    (screens / "index.html").write_text("<!doctype html>", encoding="utf-8")
    (client_dir / "client.js").write_text("// sibling client", encoding="utf-8")
    app = build_web_app(_callbacks([]), page_dir=screens)

    async def run() -> None:
        async with TestClient(TestServer(app)) as client:
            res = await client.get("/client.js")
            assert res.status == HTTPStatus.OK
            assert "sibling client" in await res.text()

    asyncio.run(run())


def test_adp2_ws_dispatches_preferences() -> None:
    """WebSocket adapter dispatches homie.preferences/1 to on_preferences callback."""
    seen: list[dict[str, object]] = []
    base_cb = _callbacks([])
    callbacks = WebCallbacks(
        pair=base_cb.pair,
        verify=base_cb.verify,
        on_hello=base_cb.on_hello,
        on_request=base_cb.on_request,
        on_stop=base_cb.on_stop,
        on_approval=base_cb.on_approval,
        waiting=base_cb.waiting,
        on_preferences=lambda _c, data: (
            seen.append(data)
            or Answer(format="homie.answer/1", request_id="pref-0", status="done", shown="Saved.")
        ),
    )
    app = build_web_app(callbacks)

    async def run() -> None:
        async with (
            TestClient(TestServer(app)) as client,
            client.ws_connect("/ws", protocols=("homie.v1", f"homie.token.{SAMPLE_AUTH}")) as ws,
        ):
            await ws.send_json({"format": "homie.preferences/1", "revision": 0})
            reply = Answer.model_validate_json(await ws.receive_str())
            assert reply.status == "done"

    asyncio.run(run())
    assert len(seen) == 1
