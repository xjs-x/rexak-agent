"""Main 的普通任务减负与图维护剪枝。"""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID

import pytest
from a2a.types import TaskState
from sqlalchemy import select

from agent_workbench.agent.middleware.collaboration import CollaborationMiddleware
from agent_workbench.agent.prompts.system import SYSTEM_PROMPT
from agent_workbench.config.settings import Settings
from agent_workbench.domain.agent_delegations import DelegationManager
from agent_workbench.domain.graph_sync import review_ready
from agent_workbench.domain.missions import dispatch_due_missions
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    MissionEventRow,
)
from agent_workbench.runtime.work_items import start_ready_work_items
from agent_workbench.tools.registry import ToolSelection, build_tools
from tests.integration.test_ultra_collaboration import toolbox
from tests.integration.test_work_items import (
    _create_t2,
    attempt_settings,
    make_mission,
    make_task,
    patch_transport,
    sleep_main,
    worker_result,
)
from tests.integration.test_work_items import (
    isolate_work_items as isolate_work_items,
)

pytestmark = pytest.mark.integration


async def test_ordinary_work_item_completion_does_not_wake_main(database, settings, monkeypatch):
    """#4：还有其它工作在跑时，普通完成只进持久记录；重要结果才产生唤醒事件。"""
    fixture = await make_mission(database)
    records = patch_transport(database, monkeypatch)
    await sleep_main(database, fixture)
    quiet = await _create_t2(database, settings, fixture, call_id="quiet", objective="普通局部工作")
    loud = await _create_t2(
        database,
        settings,
        fixture,
        call_id="loud",
        objective="影响全局方向",
        notify_main_on_completion=True,
    )
    queued = await _create_t2(database, settings, fixture, call_id="queued", objective="排队中的工作")
    assert all(item["ok"] for item in (quiet, loud, queued))

    async def submit(_self, request_id, payload):
        async with database.session() as db:
            row = await db.get(AgentDelegationRow, request_id)
            assert row is not None
            context_id = row.context_id
        records[request_id] = {
            "phase": "running",
            "task_id": f"task-{request_id}",
            "worker_id": row.worker_id,
            "task": {"contextId": str(context_id)},
        }
        return make_task(request_id, context_id=context_id)

    monkeypatch.setattr("agent_workbench.execution.a2a_worker.A2AWorkerClient.submit", submit)
    started = await start_ready_work_items(
        database, attempt_settings(settings).model_copy(update={"mission_work_item_slots": 2})
    )
    assert len(started) == 2
    async with database.session() as db:
        attempts = list(
            (
                await db.scalars(
                    select(AgentDelegationRow).where(AgentDelegationRow.id.in_(started))
                )
            ).all()
        )
        by_item = {str(row.work_item_id): row for row in attempts}
    quiet_attempt = by_item[quiet["work_item"]["id"]]
    loud_attempt = by_item[loud["work_item"]["id"]]

    async def finish(attempt: AgentDelegationRow) -> None:
        assert attempt.context_id is not None
        await DelegationManager(
            database, settings, fixture.session_id, attempt.parent_run_id
        ).project_attempt(
            attempt.id,
            make_task(
                attempt.id,
                context_id=attempt.context_id,
                state=TaskState.TASK_STATE_COMPLETED,
                result=worker_result(attempt.id, attempt.context_id),
            ),
        )

    await finish(quiet_attempt)
    async with database.session() as db:
        events = list(
            (
                await db.scalars(
                    select(MissionEventRow).where(
                        MissionEventRow.mission_id == fixture.mission_id,
                        MissionEventRow.kind.in_(["work_item_result", "worker_completed"]),
                    )
                )
            ).all()
        )
    assert events == [], "普通完成不应唤醒 Main"
    assert await dispatch_due_missions(database) == []

    await finish(loud_attempt)
    async with database.session() as db:
        events = list(
            (
                await db.scalars(
                    select(MissionEventRow).where(
                        MissionEventRow.mission_id == fixture.mission_id,
                        MissionEventRow.kind == "work_item_result",
                    )
                )
            ).all()
        )
    assert len(events) == 1
    assert events[0].payload["work_item_id"] == loud["work_item"]["id"]
    assert await dispatch_due_missions(database)


async def test_finding_is_delivered_once_across_paths(database, settings):
    """同一发现不能同时经 MissionEvent 与 findings 两条路径重复进入 Main 上下文。"""
    from agent_workbench.agent.context import RunContext
    from agent_workbench.domain.missions import record_event
    from agent_workbench.persistence.tables import MissionRow

    fixture = await make_mission(database)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        # MissionEvent 已包含同一条发现的摘要与来源引用。
        await record_event(
            db,
            mission,
            kind="worker_finding",
            source_delegation_id=fixture.worker_id,
            payload={
                "event_id": "finding-1",
                "sequence": 1,
                "delegation_id": str(fixture.worker_id),
                "summary": "重要线索",
            },
        )
    box = toolbox(
        database,
        settings,
        SimpleNamespace(session_id=fixture.session_id, run_id=fixture.first_run_id),
    )
    middleware = CollaborationMiddleware()
    from langgraph.runtime import Runtime

    first = await middleware.abefore_model(
        {"messages": []}, Runtime(context=RunContext(toolbox=box))
    )
    assert first is not None
    assert first["collaboration_cursor"]["sequence"] == 1
    second = await middleware.abefore_model(
        {
            "messages": first["messages"],
            "mission_delivery_ids": first["mission_delivery_ids"],
            "collaboration_cursor": first["collaboration_cursor"],
        },
        Runtime(context=RunContext(toolbox=box)),
    )
    assert second is None, "同一发现不得再次注入"
    # 投递只发生一次；协作服务仍可按需查询自己的持久记录（此处未创建候选发现）。


def test_main_tools_expose_work_item_queries():
    """#6：剪枝不能删掉 Main 查询真实工作状态的能力。"""
    names = {item.name for item in build_tools(ToolSelection(ultra=True))}
    assert {"list_work_items", "get_work_item"} <= names
    assert "list_work_items" in SYSTEM_PROMPT and "get_work_item" in SYSTEM_PROMPT
    # 计划与图仍然是可选能力，没有被删除。
    assert "update_plan" in names and "get_graph" in names


def test_forced_graph_review_is_off_by_default():
    """#7：图维护不再强制消耗一个只允许图工具的模型轮次。"""
    assert Settings.model_fields["graph_bounded_review"].default is False
    import asyncio

    box = SimpleNamespace(
        settings=Settings(),
        graph_review_window_id="review:1",
        graph_sync_snapshot=None,
    )
    assert asyncio.run(review_ready(box, None, False)) is False


def test_budget_and_trust_are_projected():
    """资源语义必须对调用方可读：每项上限、共享额度、结果可信度分开表达。"""
    from agent_workbench.domain import work_items

    row = SimpleNamespace(
        id=UUID(int=1),
        mission_id=UUID(int=2),
        objective="x",
        background="",
        origin_kind="worker",
        origin_delegation_id=None,
        source_work_item_id=None,
        evidence_refs=[],
        state="completed",
        claimed_by_delegation_id=None,
        claim_version=1,
        claim_expires_at=None,
        max_operations=4,
        operations_used=2,
        budget_state="allocated",
        result_trust="invalid",
        attempt_count=1,
        max_attempts=2,
        reuse_source_context=False,
        notify_main_on_completion=False,
        result_artifact_id=None,
        result_summary="结果校验失败",
        completed_at=None,
        created_at=None,
        updated_at=None,
    )
    projection = json.loads(json.dumps(work_items.projection(cast(Any, row)), default=str))
    assert projection["budget_state"] == "allocated"
    assert projection["result_trust"] == "invalid"
    assert projection["result_usable"] is False
