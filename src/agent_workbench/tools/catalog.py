"""Tool metadata is derived from live definitions, never a second schema store."""

import hashlib
import json
from typing import Annotated

from langchain.tools import ToolRuntime
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.types import Command
from pydantic import Field

from agent_workbench.agent.context import RunContext

_DEFERRED_EXACT = frozenset({
    "list_execution_templates",
    "get_execution_template",
    "register_execution_template",
    "run_execution_template",
    "browser_login",
    "browser_press",
    "browser_screenshot",
    "browser_download",
    "list_test_identities",
    "get_graph",
    "update_graph",
    "graph_overview",
    "graph_query",
    "read_shared_graph",
    "review_finding_evidence",
    "generate_report",
    "search_attachment",
    "edit_file_batch",
    "glob_files",
    "search_files",
    "search_evidence",
    "search_history",
    "session_info",
    "list_jobs",
    "wait_for_resources",
    "set_execution_duty",
    "list_execution_duties",
    "cancel_execution_duty",
    "start_monitor",
    "export_execution_output",
    "shell_resize",
    "shell_list",
    "list_work_items",
    "get_work_item",
    "list_worker_traces",
    "search_worker_traces",
    "get_worker_trace",
    "unload_skill",
    "read_skill_resource",
    "run_skill_script",
})


def is_deferred(name: str) -> bool:
    return name.startswith(("binary_", "mcp__")) or name in _DEFERRED_EXACT


def descriptors(tools) -> list[dict]:
    result = []
    for item in tools:
        spec = convert_to_openai_tool(item)["function"]
        result.append({"name": spec["name"], "description": spec.get("description", ""),
            "parameters": spec.get("parameters", {}), "source": "mcp" if spec["name"].startswith("mcp__") else "builtin",
            "group": spec["name"].split("_", 1)[0], "deferred": is_deferred(spec["name"]),
            "available": True, "roles": ["main"], "definition_hash": hashlib.sha256(
                json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()).hexdigest()})
    return result


def catalog_tool(tools):
    entries = descriptors(tools)
    by_name = {entry["name"]: entry for entry in entries}

    @tool
    async def search_tools(runtime: ToolRuntime[RunContext], query: str = "", load_names: Annotated[list[str], Field(max_length=20)] | None = None,
                           offset: Annotated[int, Field(ge=0)] = 0, limit: Annotated[int, Field(ge=1, le=20)] = 5,
                           load_results: bool = True) -> Command:
        """按关键词相关度搜索授权工具，可用英文用途/工具名；空query分页浏览。默认自动加载本页匹配工具（load_results=true），或用 load_names 指定名称加载；原始 Schema 下一轮生效，不执行或扩权。"""
        if not offset >= 0 or not 1 <= limit <= 20 or len(load_names or []) > 20:
            raise ValueError("invalid_tool_catalog_page")
        missing = set(load_names or []) - by_name.keys()
        if missing:
            raise ValueError(f"tool_not_available: {sorted(missing)}")
        words = query.casefold().split()
        def score(entry):
            name = entry["name"].casefold().replace("_", " ")
            body = (name + " " + entry["description"]).casefold()
            return sum(4 if word in name else 1 for word in words if word in body)

        matches = sorted((e for e in entries if not words or score(e)), key=score, reverse=True)
        if load_names and not words:
            matches = [by_name[name] for name in dict.fromkeys(load_names)]
        page = matches[offset:offset+limit]
        loaded = list(dict.fromkeys(load_names or ([entry["name"] for entry in page] if load_results and words else [])))
        value = {"tools": [{k: v for k, v in entry.items() if k != "parameters"} for entry in matches[offset:offset+limit]],
            "total": len(matches), "next_offset": offset+limit if offset+limit < len(matches) else None,
            "loaded": loaded, "schemas_apply": "next_model_request",
            "groups": sorted({entry["group"] for entry in entries}),
            **({"hint": "No lexical matches; try an English capability keyword or empty query to browse."} if not matches else {})}
        return Command(update={"loaded_tools": loaded, "messages": [ToolMessage(
            content=json.dumps(value, ensure_ascii=False), tool_call_id=runtime.tool_call_id)]})

    return search_tools
