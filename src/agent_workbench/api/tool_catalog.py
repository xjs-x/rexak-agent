"""Read-only catalog derived from the currently configured Main tool definitions."""

from dataclasses import replace

from fastapi import APIRouter, Request

from agent_workbench.api.auth import LocalAuth
from agent_workbench.config.settings import get_settings
from agent_workbench.tools.catalog import descriptors
from agent_workbench.tools.registry import build_tools, default_selection

router = APIRouter(prefix="/api", tags=["tools"])


@router.get("/tools/catalog")
async def read_tool_catalog(request: Request) -> dict:
    cfg = get_settings()
    auth = LocalAuth(cfg)
    auth.check_origin(request)
    auth.require_session(request)
    tools = build_tools(replace(default_selection(cfg), ultra=True))
    return {"tools": descriptors(tools), "availability_scope": "configured_main_tools",
        "note": "执行能力由每次运行的 Executor 预检与授权快照决定；目录存在不证明当前执行端在线。Worker 按自己的任务授权目录发现工具。"}
