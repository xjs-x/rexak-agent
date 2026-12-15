"""An explicit sleep ends the official loop, without a fabricated final answer."""

from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, ToolMessage

from agent_workbench.agent.context import RunContext
from agent_workbench.agent.middleware.mission_sleep import MissionSleepMiddleware, committed_sleep
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.contracts.enums import CompletionReason, RunStatus
from agent_workbench.persistence.tables import AgentDelegationRow, RunRow
from agent_workbench.runtime.runner import AgentRunner
from agent_workbench.tools.mission import set_mission_state
from tests.integration.test_mission_lifecycle import make_mission
from tests.integration.test_ultra_collaboration import toolbox
from tests.support.scripted_model import ScriptedChatModel, final_text, tool_call

pytestmark = pytest.mark.integration


async def test_explicit_sleep_stops_before_next_model_and_preserves_workers(database, settings):
    sid, rid, _mid, workers = await make_mission(database, settings, workers=1)
    box = toolbox(database, settings, SimpleNamespace(session_id=sid, run_id=rid))
    model = ScriptedChatModel(responses=[tool_call("set_mission_state", {"action": "sleep", "reason": "await peer"}, "sleep-now"), final_text("must not be called")])
    graph = create_agent(model, tools=[set_mission_state], middleware=[MissionSleepMiddleware()],
        state_schema=AgentGraphState, context_schema=RunContext)
    values = await graph.ainvoke(cast(Any, {"messages": [HumanMessage(content="sleep while peer continues")],
        "active_run_id": str(rid), "dispatch_control_version": 0}), context=RunContext(toolbox=box))
    assert len(model.seen_message_counts) == 1 and isinstance(values["messages"][-1], ToolMessage)
    assert await committed_sleep(database, rid, values)
    assert not await committed_sleep(database, rid, {**values, "messages": [*values["messages"], HumanMessage(content="new instruction")]})
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    runtime = SimpleNamespace(graph=SimpleNamespace(aget_state=AsyncMock(return_value=SimpleNamespace(next=(), values=values))))
    async with database.session() as db:
        run = await db.get(RunRow, rid)
    status, reason = await runner._resolve_after_segment(cast(Any, runtime), run, cast(Any, SimpleNamespace(thread_id="sleep")), cast(Any, None))
    assert status is RunStatus.COMPLETED and reason is CompletionReason.MODEL_FINISHED
    async with database.session() as db:
        assert (await db.get(AgentDelegationRow, workers[0])).state == "working"
