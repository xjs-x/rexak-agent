"""Deterministic P1 regressions on actual PostgreSQL, official graph and SDK."""

import asyncio
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.messages import HumanMessage

from agent_workbench.agent.context import RunContext
from agent_workbench.agent.middleware.collaboration import CollaborationMiddleware
from agent_workbench.agent.middleware.mission_sleep import MissionSleepMiddleware
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.contracts.enums import RunStatus
from agent_workbench.contracts.mcp import MCPRequest
from agent_workbench.domain.mcp_client import execute_mcp
from agent_workbench.domain.missions import (
    claim_for_running_run,
    confirm_checkpoint_deliveries,
    dispatch_due_missions,
    record_event,
)
from agent_workbench.integrations.mcp_runtime import close_clients, pool
from agent_workbench.persistence.tables import MissionEventRow, MissionRow, RunRow, ToolOperationRow
from agent_workbench.runtime.runner import AgentRunner
from agent_workbench.tools.mission import set_mission_state
from tests.integration.test_mcp_client import mcp_actor as mcp_actor
from tests.integration.test_mission_lifecycle import make_mission
from tests.integration.test_ultra_collaboration import toolbox
from tests.support.scripted_model import ScriptedChatModel, final_text, tool_call

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("after_end", [False, True])
async def test_sleep_event_race(database, settings, after_end):
    sid, rid, mid, _ = await make_mission(database, settings, workers=1)
    event_ids = [uuid4(), uuid4()]

    async def arrive():
        async with database.transaction() as db:
            mission = await db.get(MissionRow, mid)
            for eid in event_ids:
                await record_event(
                    db,
                    mission,
                    kind="worker_observation",
                    event_id=eid,
                    payload={"summary": "new evidence"},
                )
        assert await dispatch_due_missions(database) == []
        async with database.transaction() as db:
            assert await claim_for_running_run(db, await db.get(RunRow, rid), set()) == []

    class BeforeSleep(AgentMiddleware[AgentGraphState, RunContext]):
        async def abefore_model(self, state, runtime):
            if len(state["messages"]) > 1 and not after_end:
                await arrive()

    model = ScriptedChatModel(
        responses=[
            tool_call("set_mission_state", {"action": "sleep", "reason": "wait"}, "sleep-p1"),
            final_text("unexpected"),
        ]
    )
    box = toolbox(database, settings, SimpleNamespace(session_id=sid, run_id=rid))
    graph = create_agent(
        model,
        tools=[set_mission_state],
        middleware=[BeforeSleep(), CollaborationMiddleware(), MissionSleepMiddleware()],
        state_schema=AgentGraphState,
        context_schema=RunContext,
    )
    values = await graph.ainvoke(
        cast(
            Any,
            {
                "messages": [HumanMessage(content="wait")],
                "active_run_id": str(rid),
                "dispatch_control_version": 0,
            },
        ),
        context=RunContext(toolbox=box),
    )
    assert len(model.seen_message_counts) == 1
    if after_end:
        await arrive()
    from unittest.mock import AsyncMock

    runtime = SimpleNamespace(
        graph=SimpleNamespace(
            aget_state=AsyncMock(return_value=SimpleNamespace(next=(), values=values))
        )
    )
    async with database.session() as db:
        run = await db.get(RunRow, rid)
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    status, _ = await runner._resolve_after_segment(
        cast(Any, runtime), run, cast(Any, SimpleNamespace(thread_id="p1")), cast(Any, None)
    )
    assert status is RunStatus.COMPLETED
    from agent_workbench.domain.run_state import set_run_status

    async with database.transaction() as db:
        await set_run_status(db, run_id=rid, target=RunStatus.COMPLETED)
    new = await dispatch_due_missions(database)
    assert len(new) == 1 and new[0] != rid
    assert await dispatch_due_missions(database) == new
    async with database.transaction() as db:
        successor = await db.get(RunRow, new[0])
        successor.status = "running"
        events = await claim_for_running_run(db, successor, set())
        assert {e.id for e in events} == set(event_ids)
    successor_model = ScriptedChatModel(responses=[final_text("events received")])
    from langgraph.checkpoint.memory import InMemorySaver

    resumed_graph = create_agent(
        successor_model,
        tools=[],
        middleware=[CollaborationMiddleware()],
        state_schema=AgentGraphState,
        context_schema=RunContext,
        checkpointer=InMemorySaver(),
    )
    new_values = await resumed_graph.ainvoke(
        cast(
            Any,
            {
                "messages": [HumanMessage(content="resume")],
                "active_run_id": str(new[0]),
                "dispatch_control_version": 0,
            },
        ),
        config={"configurable": {"thread_id": str(new[0])}},
        context=RunContext(
            toolbox=toolbox(database, settings, SimpleNamespace(session_id=sid, run_id=new[0]))
        ),
    )
    assert set(new_values["mission_delivery_ids"]) == {str(e) for e in event_ids}
    assert not set(values.get("mission_delivery_ids", [])) & set(new_values["mission_delivery_ids"])
    async with database.transaction() as db:
        successor = await db.get(RunRow, new[0])
        await confirm_checkpoint_deliveries(db, successor, set(new_values["mission_delivery_ids"]))
        assert await claim_for_running_run(db, successor, set()) == []
        for eid in event_ids:
            assert (await db.get(MissionEventRow, eid)).claimed_run_id == new[0]


async def test_main_unknown_blocks_cancel(database, settings, mcp_actor, monkeypatch):
    actor, marker = mcp_actor
    page = await execute_mcp(actor, MCPRequest(server_id="fixture"), "discover")
    spec = next(t for t in page["tools"] if t["name"] == "record_then_exit")
    request = MCPRequest(
        server_id="fixture",
        action="call",
        tool_name=spec["name"],
        definition_hash=spec["definition_hash"],
    )
    result = await execute_mcp(actor, request, "lost")
    assert result["status"] == "unknown"
    assert await execute_mcp(actor, request, "lost") == result
    assert marker.read_text(encoding="utf-8").splitlines() == ["one-execution"]
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    async with database.session() as db:
        run = await db.get(RunRow, actor.run_id)
    assert not await runner._cancel_active_jobs(run)
    from starlette.requests import Request

    from agent_workbench.api.routes import MissionControlInput, control_mission
    from agent_workbench.domain.missions import create_for_run

    async with database.transaction() as db:
        run = await db.get(RunRow, actor.run_id)
        mission = await create_for_run(db, run, "MCP cancellation")
        mid = mission.id
    monkeypatch.setattr(
        "agent_workbench.api.routes.get_auth",
        lambda: SimpleNamespace(
            check_origin=lambda _r: None,
            require_session=lambda _r: None,
            require_csrf=lambda _r, _t: None,
        ),
    )
    monkeypatch.setattr("agent_workbench.persistence.db.get_database", lambda: database)
    receipt = await control_mission(
        mid,
        Request({"type": "http", "headers": []}),
        MissionControlInput(action="cancel"),
        "p1-cancel",
    )
    assert receipt["mission"]["status"] == "cancelling"
    outcome = await runner._drive(actor.run_id)
    assert outcome is not None
    assert outcome.status is RunStatus.CANCELLING and "已确认取消" not in outcome.detail
    async with database.session() as db:
        assert (await db.get(MissionRow, mid)).status == "cancelling"
        assert (await db.get(ToolOperationRow, UUID(result["operation_id"]))).status == "unknown"
    async with database.transaction() as db:
        op = await db.get(ToolOperationRow, UUID(result["operation_id"]))
        op.status = "succeeded"
    assert await runner._cancel_active_jobs(run)


async def test_stdio_owner_retirement(database, settings, mcp_actor, monkeypatch):
    monkeypatch.setattr("agent_workbench.integrations.mcp_runtime.RECHECK_SECONDS", 0.1)
    actor, _ = mcp_actor
    sid, rid, _mid, _ = await make_mission(database, settings)
    actor.session_id, actor.run_id = sid, rid
    await execute_mcp(actor, MCPRequest(server_id="fixture"), "old")
    holder = next(iter(pool().clients.values()))
    async with database.transaction() as db:
        (await db.get(RunRow, rid)).status = "completed"
    assert not await holder.live()
    await asyncio.wait_for(asyncio.shield(holder.task), 5)
    await asyncio.sleep(0)
    assert holder not in pool().clients.values()
    await close_clients()


async def test_inline_refutations_filter_actual_work(database, settings, monkeypatch):
    from agent_workbench.contracts.collaboration import WorkerFindingRequest
    from agent_workbench.contracts.worker_traces import TraceQuery
    from agent_workbench.domain.collaboration import CollaborationService, collaboration_signature
    from agent_workbench.domain.worker_traces import TraceScope, query_traces
    from agent_workbench.persistence.tables import AgentDelegationRow
    from tests.integration.test_work_items import TOKEN, _create_t2, patch_transport, worker_call
    from tests.integration.test_work_items import make_mission as work_mission

    cfg = settings.model_copy(update={"ultra_worker_token": TOKEN})
    fixture = await work_mission(database)
    patch_transport(database, monkeypatch)
    async with database.transaction() as db:
        host = await db.get(AgentDelegationRow, fixture.worker_id)
        host.authorization_snapshot = {
            **host.authorization_snapshot,
            "tool_allowlist": [
                *host.authorization_snapshot["tool_allowlist"],
                "publish_observation",
            ],
        }
        identity = {
            "task_id": host.a2a_task_id,
            "worker_id": host.worker_id,
            "context_id": host.context_id,
        }
    service = CollaborationService(database, cfg)

    async def publish(call_id, work=None):
        value = WorkerFindingRequest(
            **identity,
            tool_call_id=call_id,
            summary="P1_UNIQUE_REFUTATION",
            observation_kind="refutation",
            notify_main=False,
            work_item_id=work,
        )
        return await service.report(
            fixture.worker_id, value, collaboration_signature(TOKEN, fixture.worker_id, value)
        )

    old = await publish("historical")
    records = []
    for i in range(2):
        created = await _create_t2(database, cfg, fixture, call_id=f"create-{i}", start_inline=True)
        wid = UUID(created["work_item"]["id"])
        record = await publish(f"refute-{i}", wid)
        records.append((wid, UUID(created["attempt_id"]), "collaboration:" + record["event_id"]))
        await worker_call(
            database,
            cfg,
            fixture.worker_id,
            tool="work_item",
            phase="step",
            call_id=f"finish-{i}",
            arguments={"action": "finish", "work_item_id": str(wid), "summary": "done"},
        )
    scope = TraceScope(fixture.session_id, fixture.mission_id, fixture.first_run_id)
    async with database.session() as db:
        for wid, attempt, ref in records:
            for query in [
                TraceQuery(action="search", query="P1_UNIQUE", work_item_id=wid, limit=1),
                TraceQuery(action="get", delegation_id=attempt, step_refs=[ref]),
                TraceQuery(action="get", delegation_id=fixture.worker_id, step_refs=[ref]),
            ]:
                page = await query_traces(db, cfg, scope, query)
                assert [v["step_ref"] for v in page.items] == [ref] and not page.has_more
        page = await query_traces(
            db,
            cfg,
            scope,
            TraceQuery(
                action="get",
                delegation_id=fixture.worker_id,
                step_refs=["collaboration:" + old["event_id"]],
            ),
        )
        assert len(page.items) == 1
        other = TraceScope(fixture.session_id, uuid4(), fixture.first_run_id)
        assert not (
            await query_traces(db, cfg, other, TraceQuery(action="search", query="P1_UNIQUE"))
        ).items


async def test_pool_cross_run_workers_and_multiple_missions(
    database, settings, mcp_actor, monkeypatch
):
    import gc
    import weakref

    from agent_workbench.domain.run_state import create_run
    from agent_workbench.persistence.tables import AgentDelegationRow

    monkeypatch.setattr("agent_workbench.integrations.mcp_runtime.RECHECK_SECONDS", 0.1)
    actor, _ = mcp_actor
    sid, rid, mid, workers = await make_mission(database, settings, workers=1)
    actor.session_id, actor.run_id = sid, rid
    await execute_mcp(actor, MCPRequest(server_id="fixture"), "main")
    old = next(iter(pool().clients.values()))
    worker = SimpleNamespace(**vars(actor), execution_delegation_id=str(workers[0]))
    await execute_mcp(worker, MCPRequest(server_id="fixture"), "worker")
    async with database.transaction() as db:
        (await db.get(RunRow, rid)).status = "completed"
        new = await create_run(
            db,
            session_id=sid,
            objective="successor",
            provider_id="mock",
            model_name="mock",
            config_snapshot={"execution_mode": "ultra"},
        )
        new.status = "running"
        new.mission_id = mid
        new_id = new.id
    successor = SimpleNamespace(**{**vars(actor), "run_id": new_id})
    await execute_mcp(successor, MCPRequest(server_id="fixture"), "successor")
    await asyncio.wait_for(asyncio.shield(old.task), 5)
    assert len(pool().clients) == 2
    assert all(not h.task.done() for h in pool().clients.values())
    for _ in range(2):
        extra_sid, extra_rid, extra_mid, _ = await make_mission(database, settings)
        extra = SimpleNamespace(**{**vars(actor), "run_id": extra_rid, "session_id": extra_sid})
        await execute_mcp(extra, MCPRequest(server_id="fixture"), "extra")
        async with database.transaction() as db:
            (await db.get(MissionRow, extra_mid)).status = "completed"
    holders = list(pool().clients.values())
    refs = [weakref.ref(h) for h in holders]
    async with database.transaction() as db:
        (await db.get(MissionRow, mid)).status = "completed"
        (await db.get(AgentDelegationRow, workers[0])).state = "completed"
    await asyncio.gather(*(asyncio.wait_for(asyncio.shield(h.task), 5) for h in holders))
    await asyncio.sleep(0)
    assert not pool().clients
    del holders
    gc.collect()
    assert all(ref() is None for ref in refs)


async def test_old_holder_cannot_evict_replacement(mcp_actor):
    actor, _ = mcp_actor
    await execute_mcp(actor, MCPRequest(server_id="fixture"), "first")
    current = pool()
    key, old = next(iter(current.clients.items()))
    # Hold the retiring SDK context open while the same cache key is replaced.
    del current.clients[key]
    await execute_mcp(actor, MCPRequest(server_id="fixture"), "replacement")
    replacement = current.clients[key]
    assert replacement is not old
    await old.close()
    await asyncio.sleep(0)
    assert current.clients[key] is replacement
    assert not replacement.task.done()


async def test_main_end_and_cancel_use_execution_owner(database, settings):
    from agent_workbench.contracts.enums import ToolEffectClass
    from agent_workbench.tools.operation import OperationRegistry

    sid, rid, _mid, workers = await make_mission(database, settings, workers=1)
    async with database.transaction() as db:
        await OperationRegistry(db).prepare(
            run_id=rid,
            session_id=sid,
            tool_call_id="worker-leaf",
            tool_name="mcp__fixture__echo",
            arguments={},
            effect_class=ToolEffectClass.READ_ONLY,
            policy_revision=1,
            scope_revision=1,
            context_extra={"agent_delegation_id": str(workers[0]), "mcp_server_id": "fixture"},
        )
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    assert not await runner._has_unsettled_leaves([rid], main_only=True)
    assert await runner._has_unsettled_leaves([rid])
    async with database.transaction() as db:
        await OperationRegistry(db).prepare(
            run_id=rid,
            session_id=sid,
            tool_call_id="main-leaf",
            tool_name="mcp__fixture__echo",
            arguments={},
            effect_class=ToolEffectClass.READ_ONLY,
            policy_revision=1,
            scope_revision=1,
        )
    assert await runner._has_unsettled_leaves([rid], main_only=True)
