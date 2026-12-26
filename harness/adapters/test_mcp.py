"""The MCP adapter passes the shared tool tests and is honest about failures (ADP-1, ADP-2)."""

import asyncio

import pytest
from mcp.server.mcpserver import MCPServer

from harness.adapters.mcp_client.client import MAX_REPLY, McpTools
from harness.ports.errors import PortTimeoutError, ToolError
from harness.ports.test_shared import run_tool_contract_tests

SAID = "private words"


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
