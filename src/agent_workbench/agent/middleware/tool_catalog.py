"""Official create_agent model/tool middleware selects already-authorized handlers."""

from typing import Any, cast

from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import ToolMessage

from agent_workbench.agent.context import RunContext
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.tools.catalog import is_deferred


class ToolCatalogMiddleware(AgentMiddleware[AgentGraphState, RunContext]):
    def __init__(self, tools=None):
        super().__init__()
        self.available_names = {item.name for item in tools or []}

    async def abefore_model(self, state, runtime):
        del state
        if runtime.context and getattr(runtime.context, "toolbox", None):
            runtime.context.toolbox.available_tool_names = self.available_names

    async def awrap_model_call(self, request, handler):
        loaded = set(request.state.get("loaded_tools") or [])
        context = cast(RunContext | None, request.runtime.context)
        if context and getattr(context, "toolbox", None):
            for skill in context.toolbox.skill_manifest:
                loaded.update(skill.get("authorized_tools", []))
        tools = [item for item in request.tools if not is_deferred(getattr(item, "name", ""))
                 or getattr(item, "name", "") in loaded]
        return await handler(request.override(tools=tools))

    async def awrap_tool_call(self, request, handler):
        name = request.tool_call["name"]
        state: dict[str, Any] = dict(request.state)
        loaded = set(state.get("loaded_tools") or [])
        context = cast(RunContext | None, request.runtime.context)
        if context and getattr(context, "toolbox", None):
            for skill in context.toolbox.skill_manifest:
                loaded.update(skill.get("authorized_tools", []))
        if is_deferred(name) and name not in loaded:
            return ToolMessage(tool_call_id=request.tool_call["id"], content="tool_not_loaded: use search_tools(load_names=[tool_name]) before calling this tool")
        return await handler(request)
