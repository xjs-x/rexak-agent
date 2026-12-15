"""Exercise dynamic tool schemas through official create_agent, including recovery."""

from types import SimpleNamespace
from typing import Any

from langchain.agents import create_agent
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import StructuredTool, tool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import Field

from agent_workbench.agent.middleware.tool_catalog import ToolCatalogMiddleware
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.tools.catalog import catalog_tool, descriptors


class CatalogModel(BaseChatModel):
    seen: list[list[str]] = Field(default_factory=list)
    calls: int = 0
    illegal_first: bool = False

    @property
    def _llm_type(self) -> str:
        return "catalog-fixture"

    def bind_tools(self, tools, **kwargs):
        self.seen.append([t.name for t in tools])
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any):
        self.calls += 1
        last = messages[-1]
        if self.illegal_first and self.calls == 1:
            reply = AIMessage(content="", tool_calls=[{"id": "illegal", "name": "binary_fixture", "args": {}}])
        elif self.illegal_first or (isinstance(last, ToolMessage) and last.name == "binary_fixture"):
            reply = AIMessage(content="done")
        elif isinstance(last, ToolMessage):
            reply = AIMessage(content="", tool_calls=[{"id": "actual-operation", "name": "binary_fixture", "args": {}}])
        else:
            reply = AIMessage(content="", tool_calls=[{"id": "load", "name": "search_tools", "args": {"load_names": ["binary_fixture"]}}])
        return ChatResult(generations=[ChatGeneration(message=reply)])


async def test_official_agent_dynamic_schema_and_checkpoint_restore():
    executed = []

    @tool
    def binary_fixture() -> str:
        """A cold capability used to test schema discovery."""
        executed.append(True)
        return "original-result"

    tools = [binary_fixture, catalog_tool([binary_fixture])]
    model = CatalogModel()
    saver = InMemorySaver()
    agent = create_agent(model, tools=tools, state_schema=AgentGraphState, middleware=[ToolCatalogMiddleware()], checkpointer=saver)
    config: RunnableConfig = {"configurable": {"thread_id": "catalog"}}
    result = await agent.ainvoke({"messages": [HumanMessage(content="use a cold capability")]}, config)
    assert model.seen[0] == ["search_tools"]
    assert "binary_fixture" in model.seen[1]
    assert executed == [True]
    assert result["loaded_tools"] == ["binary_fixture"]
    assert any(isinstance(m, ToolMessage) and m.tool_call_id == "actual-operation" for m in result["messages"])
    restored = await agent.aget_state(config)
    assert restored.values["loaded_tools"] == ["binary_fixture"]
    entry = descriptors([binary_fixture])[0]
    assert entry["parameters"]["type"] == "object"
    assert "runtime" not in entry["parameters"].get("properties", {})


async def test_hidden_handler_cannot_be_called_before_loading():
    executed = []

    @tool
    def binary_fixture() -> str:
        """A deferred test tool."""
        executed.append(True)
        return "should-not-execute"

    agent = create_agent(CatalogModel(illegal_first=True), tools=[binary_fixture, catalog_tool([binary_fixture])],
        state_schema=AgentGraphState, middleware=[ToolCatalogMiddleware()])
    result = await agent.ainvoke({"messages": [HumanMessage(content="test hidden invocation")]})
    assert not executed
    assert any(isinstance(m, ToolMessage) and "tool_not_loaded" in m.content for m in result["messages"])


async def test_catalog_ranks_partial_keywords_and_explicitly_loads_results():
    import json

    @tool
    def browser_notice_lookup() -> str:
        """Read the latest local project schedule amendment."""
        return "fixture"

    catalog = catalog_tool([browser_notice_lookup])
    assert isinstance(catalog, StructuredTool)
    coroutine = catalog.coroutine
    assert coroutine is not None
    update = await coroutine(runtime=SimpleNamespace(tool_call_id="search"), query="document local files", load_results=True, limit=3)
    assert update.update["loaded_tools"] == ["browser_notice_lookup"]
    result = json.loads(update.update["messages"][0].content)
    assert result["total"] == 1 and result["groups"] == ["browser"]
    schema = convert_to_openai_tool(catalog)["function"]["parameters"]
    assert schema["properties"]["limit"]["maximum"] == 20
    acknowledge = await coroutine(runtime=SimpleNamespace(tool_call_id="load"), load_names=["browser_notice_lookup"], load_results=True)
    assert acknowledge.update["loaded_tools"] == ["browser_notice_lookup"]
