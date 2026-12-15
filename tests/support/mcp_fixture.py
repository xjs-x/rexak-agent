"""Harmless local official SDK server for protocol and unknown-outcome tests."""

import os
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

server = FastMCP("local-fixture", host="127.0.0.1", port=int(os.environ.get("FIXTURE_MCP_PORT", "0")))
counter = 0


@server.tool()
def session_counter() -> dict[str, int]:
    """Increment harmless in-process state to verify a persistent stdio session."""
    global counter
    counter += 1
    return {"counter": counter}


@server.tool(annotations=ToolAnnotations(readOnlyHint=True), structured_output=True)
def echo(value: str) -> dict[str, str]:
    """Return harmless structured content."""
    return {"value": value, "source": "official-sdk-fixture"}


if os.environ.get("MCP_LONG_TOOL"):
    server.tool(name=os.environ["MCP_LONG_TOOL"])(echo)


@server.resource("fixture://notice")
def notice() -> str:
    """A local reference document."""
    return "周三停用；生效日期 2026-12-01。"


for resource_index in range(12):
    server.resource(f"fixture://appendix/{resource_index}", name=f"Appendix {resource_index}")(lambda: "harmless reference")


@server.tool()
def record_then_exit() -> str:
    """Write a private test marker, then terminate before returning a receipt."""
    path = Path(os.environ["MCP_TEST_MARKER"])
    with path.open("a", encoding="utf-8") as output:
        output.write("one-execution\n")
    os._exit(0)


@server.tool()
def exit_without_receipt() -> str:
    """End this private fixture process to test a Worker with unresolved MCP outcome."""
    os._exit(0)


if __name__ == "__main__":
    server.run(transport="streamable-http" if "--http" in sys.argv else "stdio")
