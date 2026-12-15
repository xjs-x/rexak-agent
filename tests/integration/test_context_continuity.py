"""Long request views, real checkpoints and durable event receipts without network calls."""

from __future__ import annotations

import json
from copy import deepcopy
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph.message import add_messages

from agent_workbench.agent.context import RunContext
from agent_workbench.agent.middleware.collaboration import CollaborationMiddleware
from agent_workbench.agent.middleware.compaction import GuardedSummarizationMiddleware
from agent_workbench.agent.middleware.context_builder import ContextBuilderMiddleware
from agent_workbench.agent.middleware.context_updates import context_update, without_context_updates
from agent_workbench.agent.middleware.history_assistance import HistoryAssistanceMiddleware
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.domain.missions import confirm_checkpoint_deliveries, record_event
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.persistence.bootstrap import open_checkpointer_connection
from agent_workbench.persistence.tables import ArtifactRow, MissionEventRow, MissionRow, RunRow
from tests.integration.test_mission_lifecycle import make_mission
from tests.integration.test_request_budget import SummaryModel, context_for
from tests.integration.test_weakness_closure import SteppedModel
from tests.support.scripted_model import final_text, tool_call
from tests.unit.test_context_budget import profile
from tests.unit.test_history_assistance_mvp import board_for

pytestmark = pytest.mark.integration


async def test_long_loop_rebuilds_two_views_across_checkpoint_reopens(database, unique_name, monkeypatch):
    context = await context_for(database, unique_name)
    box = context.toolbox
    box.settings = box.settings.model_copy(update={"history_assistance_mode": "memory"})
    box.assert_control_current = AsyncMock()
    box.working_context = {"completed": 0}
    monkeypatch.setattr(
        "agent_workbench.agent.middleware.history_assistance.build_blackboard",
        AsyncMock(return_value=(board_for(str(box.run_id)), {})),
    )
    count = 0

    @tool
    def record_local_progress(index: int) -> str:
        """Return a fixed local record and update the request fixture."""
        box.working_context = {"completed": index}
        return json.dumps({"record": index})

    def respond(_messages):
        nonlocal count
        count += 1
        if count % 9 == 0:
            return final_text("phase finished")
        return tool_call("record_local_progress", {"index": count}, f"record-{count}")

    model = SteppedModel(steps=[respond])
    summary_model = SummaryModel(responses=[final_text("should not need compaction")])
    config: Any = {"configurable": {"thread_id": context.thread_id}, "recursion_limit": 100}
    legacy = [
        AIMessage(content="obsolete state " * 1000, id=f"legacy-{i}",
                  additional_kwargs={"host_projection": "host_context_update"})
        for i in range(50)
    ]
    for segment in range(3):
        async with open_checkpointer_connection(box.settings) as conn:
            graph = create_agent(
                model=model, tools=[record_local_progress], system_prompt="fixed system",
                middleware=cast(Any, [
                    ContextBuilderMiddleware(profile(1_000_000, 393_216)),
                    HistoryAssistanceMiddleware(profile(1_000_000, 393_216)),
                    GuardedSummarizationMiddleware(
                        model=summary_model, profile=profile(1_000_000, 393_216),
                        trigger=("tokens", 10_000), keep=("messages", 2),
                    ),
                ]),
                state_schema=AgentGraphState, context_schema=RunContext,
                checkpointer=AsyncPostgresSaver(conn),
            )
            result = await graph.ainvoke(
                cast(Any, {"objective": "reconcile local records",
                           "messages": [
                               *([HumanMessage(content="reconcile local records", id="goal"), *legacy]
                                 if segment == 0 else []),
                               HumanMessage(content="continue", id=f"segment-{segment}"),
                           ]}),
                config, context=context,
            )
            restored = await graph.aget_state(config)
            assert restored.values["messages"] == result["messages"]
            assert [m for m in result["messages"] if m.id in {v.id for v in legacy}] == legacy
            assert all(not m.additional_kwargs.get("host_projection")
                       for m in result["messages"] if m.id not in {v.id for v in legacy})

    assert count == len(model.received) == 27
    assert not summary_model.prompts
    assert box.context_manifest is not None
    assert [m["host_projection"] for m in box.context_manifest["selected_messages"]
            if m["host_projection"]] == ["host_context_update", "host_history_reference"]
    previous_facts = []
    for sent in model.received:
        projections = [m for m in sent if m.additional_kwargs.get("host_projection")]
        assert len(projections) == 2
        assert "obsolete state" not in str(sent)
        facts = without_context_updates(sent)
        assert facts[:len(previous_facts)] == previous_facts
        previous_facts = deepcopy(facts)
        calls = {call["id"] for m in facts for call in getattr(m, "tool_calls", [])}
        assert calls == {m.tool_call_id for m in facts if isinstance(m, ToolMessage)}
    assert '"completed": 26' in str(model.received[-1][-2].content)


async def test_compaction_archives_legacy_views_and_supplies_prior_summary(database, unique_name):
    context = await context_for(database, unique_name)
    summary = {
        "current_focus": "reconcile remaining entries",
        "key_findings": ["completed phase one, artifact-local"],
        "failed_approaches": ["case-sensitive matching failed"],
        "open_questions": ["who owns the final duplicate?"],
        "next_steps": [],
        "unverified_hypotheses": [],
    }
    model = SummaryModel(responses=[final_text(json.dumps(summary))])
    legacy = context_update("host_context_update", "obsolete progress snapshot")
    legacy.id = "old-host"
    state = {
        "messages": [HumanMessage(content=f"record {i}", id=f"record-{i}") for i in range(6)] + [legacy],
        "objective": "reconcile all entries",
        "user_constraints": ["use local files only"],
        "current_focus": {"intent": "review duplicate ownership"},
        "work_summary": {"summary_text": "completed phase one, artifact-local; case-sensitive matching failed"},
    }
    original = deepcopy(state)
    middleware = GuardedSummarizationMiddleware(
        model=model, trigger=("messages", 4), keep=("messages", 2)
    )
    update = await middleware.abefore_model(state, SimpleNamespace(context=context))
    assert update is not None and state == original
    assert all("obsolete progress snapshot" not in prompt for prompt in model.prompts)
    assert "completed phase one, artifact-local" in model.prompts[0]
    assert "case-sensitive matching failed" in model.prompts[0]
    assert "review duplicate ownership" in model.prompts[0]
    assert "use local files only" in model.prompts[0]
    after = cast(list[BaseMessage], add_messages(state["messages"], update["messages"]))
    assert not any(m.additional_kwargs.get("host_projection") for m in after)
    source_id = UUID(update["work_summary"]["source_archive_artifact_id"])
    async with database.session() as db:
        artifact = await db.get(ArtifactRow, source_id)
        assert artifact
        store = ArtifactStore(database.settings)
        assert store.verify(artifact.relative_key, artifact.sha256)
        archive = json.loads(store.read_bytes(artifact.relative_key))
    assert "old-host" in {m["id"] for m in archive["messages"]}
    assert update["work_summary"]["open_questions"] == summary["open_questions"]
    resumed_model = SteppedModel(steps=[lambda _: final_text("continue reconciliation")])
    resumed = create_agent(
        model=resumed_model, tools=[], middleware=[ContextBuilderMiddleware()],
        state_schema=AgentGraphState, context_schema=RunContext,
    )
    await resumed.ainvoke(cast(Any, {**state, **update, "messages": after}), context=context)
    current_view = resumed_model.received[-1][-1].content
    assert summary["open_questions"][0] in str(current_view)
    assert str(source_id) in str(current_view)
    assert update["work_summary"]["summary_artifact_id"] in str(current_view)


async def test_compaction_restart_keeps_delivery_cursor_and_pending_events(database, settings):
    session_id, run_id, mission_id, _ = await make_mission(database, settings)
    box = SimpleNamespace(
        db=database, settings=settings, session_id=session_id, run_id=run_id,
        provider_id="mock", model_name="fixture", assert_control_current=AsyncMock(),
        context_manifest=None, sdk_retries_disabled=True,
    )
    context = RunContext(toolbox=cast(Any, box), thread_id=f"continuity-{uuid4()}")
    model = SteppedModel(steps=[lambda _: final_text("read the new finding")])
    summary_model = SummaryModel(responses=[final_text("Previous finding remains in its source archive.")])
    events = []
    result: dict[str, Any] = {}
    config: Any = {"configurable": {"thread_id": context.thread_id}}
    for turn in range(2):
        async with database.transaction() as db:
            mission = await db.get(MissionRow, mission_id)
            assert mission
            event = await record_event(
                db, mission, kind="worker_finding",
                payload={"summary": f"local inventory finding {turn}"}, event_id=uuid4(),
            )
            events.append(event.id)
        async with open_checkpointer_connection(settings) as conn:
            graph = create_agent(
                model=model, tools=[], system_prompt="fixed system",
                middleware=cast(Any, [
                    ContextBuilderMiddleware(),
                    GuardedSummarizationMiddleware(
                        model=summary_model, trigger=("messages", 4), keep=("messages", 2),
                    ),
                    CollaborationMiddleware(),
                ]),
                state_schema=AgentGraphState, context_schema=RunContext,
                checkpointer=AsyncPostgresSaver(conn),
            )
            result = await graph.ainvoke(
                cast(Any, {"objective": "reconcile local inventory",
                           "messages": [HumanMessage(content=f"local record {turn}-{i}") for i in range(6)]}),
                config, context=context,
            )
            assert set(result["mission_delivery_ids"]) == {str(e) for e in events}

    # The first receipt was deliberately left pending in the business database.
    # Its committed checkpoint ID suppresses redelivery after compaction/reopen.
    assert sum(m.id == f"mission-event:{events[0]}" for m in model.received[-1]) == 0
    assert sum(m.id == f"mission-event:{events[1]}" for m in model.received[-1]) == 1
    async with database.transaction() as db:
        run = await db.get(RunRow, run_id)
        assert run
        await confirm_checkpoint_deliveries(db, run, set(result["mission_delivery_ids"]))
        for event_id in events:
            row = await db.get(MissionEventRow, event_id)
            assert row and row.delivered_at and row.delivery_run_id == run_id
        source = await db.get(ArtifactRow, UUID(result["work_summary"]["source_archive_artifact_id"]))
        assert source
        archive = json.loads(ArtifactStore(settings).read_bytes(source.relative_key))
        assert f"mission-event:{events[0]}" in {m["id"] for m in archive["messages"]}
