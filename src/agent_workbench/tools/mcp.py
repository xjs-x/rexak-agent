"""Stable gateway for discovered external schemas, preserving original MCP identities."""

import json
from typing import Any

from langchain.tools import ToolRuntime
from langchain_core.tools import tool

from agent_workbench.agent.context import RunContext
from agent_workbench.contracts.mcp import MCPRequest
from agent_workbench.domain.mcp_client import execute_mcp


@tool
async def mcp_client(runtime: ToolRuntime[RunContext], server_id: str = "", action: str = "discover",
                      tool_name: str | None = None, arguments: dict[str, Any] | None = None,
                      definition_hash: str | None = None, uri: str | None = None, cursor: int = 0) -> str:
    """发现已授权 MCP 服务/工具/资源，或用发现所得名称、Schema、definition_hash 调用。结果原件归 Artifact；unknown 不自动重发。"""
    if not server_id:
        from agent_workbench.integrations.mcp import configuration

        return json.dumps({"servers": [{"id": s.id, "name": s.name, "transport": s.transport} for s in
            configuration(runtime.context.toolbox.settings).servers if s.enabled and "main" in s.roles]})
    result = await execute_mcp(runtime.context.toolbox, MCPRequest.model_validate({"server_id": server_id,
        "action": action, "tool_name": tool_name, "arguments": arguments or {}, "definition_hash": definition_hash,
        "uri": uri, "cursor": cursor}), runtime.tool_call_id or "")
    return json.dumps(result, ensure_ascii=False)
