"""The MCP adapter passes the shared tool tests and is honest about failures (ADP-1, ADP-2)."""

import asyncio
import logging
import threading
from collections.abc import Generator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, override

import pytest
from mcp import types
from mcp.server.context import ServerRequestContext
from mcp.server.lowlevel import Server
from mcp.server.mcpserver import Image, MCPServer

from harness.adapters.mcp_client.client import CUT, MAX_REPLY, McpTools
from harness.ports.errors import PortTimeoutError, ToolError
from harness.ports.test_shared import run_tool_contract_tests

SAID = "private words"
PLANTED = "planted-key"


def _server() -> MCPServer:
    server = MCPServer("demo", log_level="CRITICAL")

    @server.tool()
    def echo(value: str) -> str:
        """Say it back."""
        return value

    @server.tool()
    def breaks(value: str) -> str:
        """Fail half way."""
        raise RuntimeError(value)

    @server.tool()
    def floods(value: str) -> str:
        """Reply with far too much."""
        return value * MAX_REPLY

    @server.tool()
    async def hangs(value: str) -> str:
        """Never answer in time."""
        return await asyncio.sleep(5, value)

    return server


def test_adp1_the_mcp_adapter_passes_the_shared_tool_tests() -> None:
    run_tool_contract_tests(lambda: McpTools({"demo": _server()}))


def test_adp1_a_failure_after_sending_is_reported_as_not_known() -> None:
    tools = McpTools({"demo": _server()})
    for tool in ("breaks", "hangs"):
        with pytest.raises(PortTimeoutError):
            tools.call("demo", tool, SAID, deadline_s=1.0)
    assert len(tools.call("demo", "floods", "ab", deadline_s=5.0)) == MAX_REPLY


def test_adp2_a_server_that_cannot_be_reached_did_nothing_and_repeats_no_words() -> None:
    tools = McpTools({"demo": "http://127.0.0.1:1/mcp"})
    with pytest.raises(ToolError) as error:
        tools.call("demo", "echo", SAID, deadline_s=5.0)
    assert SAID not in str(error.value)
    assert error.value.__cause__ is None


class _Refuses(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        """Answer every request with a server error."""
        self.send_response(500)
        self.end_headers()

    @override
    def log_message(self, format: str, *args: object) -> None:
        """Keep the stand-in quiet."""


@contextmanager
def _refusing_server() -> Generator[str]:
    server = HTTPServer(("127.0.0.1", 0), _Refuses)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/mcp"
    finally:
        server.shutdown()
        server.server_close()


def test_adp2_a_key_in_an_address_reaches_no_log(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    with _refusing_server() as address, pytest.raises(ToolError):
        McpTools({"demo": f"{address}?api_key={PLANTED}"}).call(
            "demo", "echo", SAID, deadline_s=5.0
        )
    assert PLANTED not in caplog.text
    assert SAID not in caplog.text


def _paged(pages: int) -> Server[Any]:
    """A server that lists one tool on each page; only the last is ``echo``."""

    async def listed(
        _: ServerRequestContext[Any], params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        page = int(params.cursor) if params and params.cursor else 0
        name = "echo" if page == pages - 1 else f"other{page}"
        return types.ListToolsResult(
            tools=[types.Tool(name=name, input_schema={"type": "object"})],
            next_cursor=str(page + 1) if page < pages - 1 else None,
        )

    async def called(
        _: ServerRequestContext[Any], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        said = str((params.arguments or {})["value"])
        return types.CallToolResult(content=[types.TextContent(type="text", text=said)])

    return Server("paged", on_list_tools=listed, on_call_tool=called)


def test_adp1_a_tool_on_a_later_page_of_the_list_is_found() -> None:
    tools = McpTools({"demo": _paged(3)})
    assert tools.call("demo", "echo", "soap", deadline_s=5.0) == "soap"


def test_adp1_a_reply_that_was_cut_says_so() -> None:
    reply = McpTools({"demo": _server()}).call("demo", "floods", "ab", deadline_s=5.0)
    assert CUT
    assert reply.endswith(CUT)


def test_adp1_a_list_without_end_is_given_up_on() -> None:
    with pytest.raises(ToolError):
        McpTools({"demo": _paged(1000)}).call("demo", "echo", "soap", deadline_s=5.0)


def test_adp1_a_reply_that_is_not_text_is_not_known() -> None:
    server = MCPServer("demo", log_level="CRITICAL")

    @server.tool()
    def pictures(value: str) -> Image:
        """Reply with a picture."""
        return Image(data=value.encode(), format="png")

    with pytest.raises(PortTimeoutError):
        McpTools({"demo": server}).call("demo", "pictures", "x", deadline_s=5.0)
    http_tools = McpTools({"a": "http://127.0.0.1:8080/mcp", "m": server})
    assert http_tools.target_digest("a", deadline_s=1.0) != http_tools.target_digest(
        "m", deadline_s=1.0
    )
    assert http_tools.target_digest("none", deadline_s=1.0) == ""
    with pytest.raises(PortTimeoutError):
        http_tools.target_digest("a", deadline_s=0.0)
