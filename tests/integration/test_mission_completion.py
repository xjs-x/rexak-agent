"""Mission 完成决定与空闲语义：真实官方主图 + 受控模型 + 真实 PostgreSQL。

这里验证的是**协议与生命周期**：受控模型按脚本发出 ToolCall，
不代表真实模型的探索效果。
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import ToolMessage
from sqlalchemy import delete, select, update

from agent_workbench.agent import factory
from agent_workbench.agent.factory import build_agent_middleware
from agent_workbench.agent.middleware.collaboration import CollaborationMiddleware
from agent_workbench.api.app import create_app
from agent_workbench.config.catalog import default_price_catalog
from agent_workbench.contracts.enums import CompletionReason, RunStatus
from agent_workbench.domain.missions import (
    IDLE_REVIEW_LIMIT,
    confirm_checkpoint_deliveries,
    dispatch_due_missions,
    record_event,
)
from agent_workbench.models.provider import ModelBinding
from agent_workbench.persistence.repositories import SessionRepository
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    EventRow,
    MissionEventRow,
    MissionRow,
    RunRow,
    WorkItemRow,
)
from agent_workbench.runtime.runner import AgentRunner
from agent_workbench.tools.registry import ToolSelection, build_tools
from tests.integration.test_instruction_scope import create_task
from tests.integration.test_ultra_collaboration import toolbox
from tests.integration.test_weakness_closure import SteppedModel, _call
from tests.support.executor_fixtures import FakeExecutor
from tests.support.scripted_model import ScriptedChatModel, final_text
from tests.unit.test_context_budget import profile

pytestmark = pytest.mark.integration


@pytest.fixture(autouse=True)
async def isolate_mission_scheduler(database):
    async def clear() -> None:
        async with database.transaction() as db:
            await db.execute(delete(MissionEventRow))
            await db.execute(update(RunRow).values(mission_id=None))
            await db.execute(update(AgentDelegationRow).values(mission_id=None))
            await db.execute(delete(MissionRow))

    await clear()
    yield
    await clear()


async def _finalize_stage(database, settings, run_id: UUID) -> AgentRunner:
    async with database.session() as db:
        run = await db.get(RunRow, run_id)
        assert run is not None
        generation, version = int(run.owner_generation), int(run.control_version)
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    status = await runner._finalize(
        run_id,
        RunStatus.COMPLETED,
        detail="",
        completion_reason=CompletionReason.MODEL_FINISHED,
        expected_generation=generation,
        expected_control_version=version,
    )
    assert status is RunStatus.COMPLETED
    return runner


async def _make_mission(database, *, execution_mode: str = "ultra"):
    async with database.transaction() as db:
        if execution_mode == "ultra":
            parent = await SessionRepository(db).create(
                project_id=None,
                title="Mission completion fixture",
                scope_snapshot={},
                policy_snapshot={},
                execution_mode="ultra",
            )
            parent_id = parent.id
        else:
            # 新任务只支持 Ultra；Standard 仅用于验证历史会话的生命周期兼容性。
            from agent_workbench.persistence.tables import SessionRow

            legacy = SessionRow(
                title="legacy standard fixture",
                thread_id=str(uuid4()),
                scope_snapshot={},
                policy_snapshot={},
                execution_mode="standard",
            )
            db.add(legacy)
            await db.flush()
            parent_id = legacy.id
        from agent_workbench.domain.missions import create_for_run
        from agent_workbench.domain.run_state import create_run

        if execution_mode == "ultra":
            run = await create_run(
                db,
                session_id=parent_id,
                objective="受控 Mission 生命周期",
                provider_id="mock",
                model_name="mock",
                config_snapshot={"execution_mode": execution_mode},
            )
        else:
            run = RunRow(
                session_id=parent_id,
                objective="受控 Mission 生命周期",
                provider_id="mock",
                model_name="mock",
                status="running",
                config_snapshot={"execution_mode": "standard"},
            )
            db.add(run)
            await db.flush()
        mission = await create_for_run(db, run, run.objective)
        run.status, run.owner, run.owner_generation = "running", "test-owner", 1
        run.lease_until = datetime.now(UTC) + timedelta(minutes=5)
        await db.flush()
        return parent_id, run.id, mission.id


async def test_complete_decision_settles_its_own_run_with_one_archive(
    database, settings, monkeypatch, unique_name
):
    """A：Main 显式 complete 后，同一个 Run 必须正常收尾，不得 mission_closed FAILED。"""
    seen: list[str] = []

    def decide(messages):
        return _call(
            "set_mission_state",
            {"action": "complete", "reason": "受控验证：长期目标已达成"},
            "mission-complete-call",
        )

    def finish(messages):
        receipts = [m for m in messages if isinstance(m, ToolMessage)]
        assert receipts, "完成决定后模型必须收到工具回执"
        seen.append(str(receipts[-1].content))
        return final_text("长期目标已完成：这是唯一的最终回复。")

    model = SteppedModel(steps=[decide, finish])
    monkeypatch.setenv("XIAOMI_API_KEY", "synthetic-never-send")
    monkeypatch.setattr(factory, "build_chat_model", lambda *_a, **_kw: model)

    class LocalExecutor(FakeExecutor):
        async def start(self):
            return None

        async def close(self):
            return None

    import agent_workbench.runtime.runner as runner_module
    from agent_workbench.execution import a2a_worker

    class AvailableWorker:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return None

        async def connect(self):
            return None

    monkeypatch.setattr(runner_module, "HttpExecutorClient", lambda *_a, **_kw: LocalExecutor())
    monkeypatch.setattr(a2a_worker, "A2AWorkerClient", lambda *_a: AvailableWorker())
    test_settings = settings.model_copy(update={"segment_decision_rounds": 2})
    with TestClient(create_app()) as client:
        _, run_id, _ = create_task(client, unique_name, objective="受控完成路径")
        runner = AgentRunner(database=database, settings=test_settings, owner="mission-completion")
        outcome = await runner.step(only_run_id=run_id)
        assert outcome is not None and outcome.status is RunStatus.COMPLETED, outcome
        assert outcome.completion_reason is CompletionReason.GOAL_ANSWERED

    assert seen, "模型没有收到完成决定的工具回执"
    assert "完成决定" in seen[-1]
    async with database.session() as db:
        run = await db.get(RunRow, run_id)
        assert run is not None and run.mission_id is not None
        mission = await db.get(MissionRow, run.mission_id)
        assert mission is not None
        assert run.status == "completed" and run.completion_reason == "goal_answered"
        assert mission.status == "completed" and mission.main_state == "completed"
        assert mission.decision_run_id == run_id
        assert mission.decision_ref == "mission-complete-call"
        assert mission.completed_at is not None
        failures = list(
            (
                await db.scalars(
                    select(EventRow).where(EventRow.run_id == run_id, EventRow.type == "error")
                )
            ).all()
        )
        assert not failures, [row.payload for row in failures]
        archives = (
            await db.scalars(
                select(EventRow).where(
                    EventRow.run_id == run_id,
                    EventRow.payload["event"].astext == "final_response_saved",
                )
            )
        ).all()
        assert len(archives) == 1
        artifact_id = archives[0].payload["artifact_id"]
        assert run.config_snapshot["completion_result_artifact_id"] == artifact_id


async def test_sleep_keeps_mission_open_without_cancelling_workers(database, settings):
    """A：sleep 让出模型资源但 Mission 与 Worker 授权保持有效。"""
    _, run_id, mission_id = await _make_mission(database)
    async with database.transaction() as db:
        from agent_workbench.domain.missions import decide

        run = await db.get(RunRow, run_id)
        assert run is not None
        locked = await decide(
            db,
            run=run,
            action="sleep",
            reason="等待 Worker 进展",
            decision_ref="call-sleep",
            review_in_seconds=120,
        )
        assert locked.status == "active" and locked.main_state == "sleeping"
        assert locked.next_review_at is not None
    await _finalize_stage(database, settings, run_id)
    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        run = await db.get(RunRow, run_id)
        assert mission is not None and mission.status == "active"
        assert mission.main_state == "sleeping"
        assert mission.next_review_at is not None
        assert run is not None and run.status == "completed"


async def test_continue_keeps_mission_open_and_does_not_complete(database, settings):
    _, run_id, mission_id = await _make_mission(database)
    async with database.transaction() as db:
        from agent_workbench.domain.missions import decide

        run = await db.get(RunRow, run_id)
        assert run is not None
        locked = await decide(
            db, run=run, action="continue", reason="继续亲自推进", decision_ref="call-continue"
        )
        assert locked.status == "active" and locked.main_state == "running"
    await _finalize_stage(database, settings, run_id)
    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        assert mission is not None and mission.status == "active"
        # 阶段自然结束只说明本轮结束；Mission 仍开放并进入可调度状态。
        assert mission.main_state in {"sleeping", "needs_user"}
        assert mission.completed_at is None


async def _idle_cycle(database, settings, mission_id: UUID) -> None:
    """模拟一次"事件已消费、Runner 重启、Main 仍没有新工作"的完整周期。"""
    awakened = await dispatch_due_missions(database)
    if not awakened:
        # review_due 尚未到期：把预约时间拨到过去再投递，模拟时间流逝。
        async with database.transaction() as db:
            mission = await db.get(MissionRow, mission_id)
            assert mission is not None and mission.next_review_at is not None
            mission.next_review_at = datetime.now(UTC) - timedelta(seconds=1)
        await asyncio.sleep(0.02)
        awakened = await dispatch_due_missions(database)
    assert awakened, "消费 no_work 后必须存在后续唤醒来源"
    async with database.transaction() as db:
        from agent_workbench.domain.run_state import set_run_status

        new_run = await db.get(RunRow, awakened[0])
        assert new_run is not None
        await set_run_status(db, run_id=new_run.id, target=RunStatus.RUNNING)
        new_run.owner, new_run.owner_generation = "test-owner", 1
        new_run.lease_until = datetime.now(UTC) + timedelta(minutes=5)
        claimed = list(
            (
                await db.scalars(
                    select(MissionEventRow.id).where(
                        MissionEventRow.mission_id == mission_id,
                        MissionEventRow.claimed_run_id == new_run.id,
                        MissionEventRow.delivered_at.is_(None),
                    )
                )
            ).all()
        )
        if claimed:
            await confirm_checkpoint_deliveries(db, new_run, {str(value) for value in claimed})
    await _finalize_stage(database, settings, awakened[0])


async def test_worker_settlement_uses_mission_anchor_across_main_runs(database, settings):
    """P1-2：第二个 Main Run 创建的 Worker，取消结算必须使用 Mission 长期执行身份。"""
    from agent_workbench.domain.run_state import create_run
    from agent_workbench.domain.worker_tools import settle_worker

    session_id, first_run_id, mission_id = await _make_mission(database)
    await _finalize_stage(database, settings, first_run_id)
    async with database.transaction() as db:
        second = await create_run(
            db,
            session_id=session_id,
            objective="第二个 Main Run 唤醒后继续",
            provider_id="mock",
            model_name="mock",
            config_snapshot={"execution_mode": "ultra"},
        )
        second.mission_id = mission_id
        second.status, second.owner, second.owner_generation = "running", "second-main", 7
        mission = await db.get(MissionRow, mission_id)
        assert mission is not None
        mission.status, mission.main_state = "active", "running"
        mission.execution_control_version += 2
        delegation = AgentDelegationRow(
            id=uuid4(),
            mission_id=mission_id,
            parent_session_id=session_id,
            parent_run_id=second.id,
            parent_tool_call_id="second-run-delegation",
            request_digest="b" * 64,
            objective="来自第二个 Main Run 的 Worker",
            context_id=uuid4(),
            context_refs=[],
            handoff_snapshot={
                "evidence_access": "session_read_v1",
                "collaboration_access": "collaboration_v1",
                "execution_access": "pi_tools_v1",
            },
            authorization_snapshot={
                "owner_generation": 7,
                "control_version": 2,
                "mission_id": str(mission_id),
                "mission_owner_generation": mission.execution_owner_generation,
                "mission_control_version": mission.execution_control_version,
                "tool_allowlist": ["bash"],
                "executor_access": True,
            },
            state="working",
            summary="",
            cancel_requested=False,
        )
        db.add(delegation)
        await db.flush()
        expected_version = mission.execution_control_version

    client = SimpleNamespace(
        execution_sync_control=AsyncMock(return_value={"applied": True, "fence": {"seq": 4}})
    )
    assert await settle_worker(
        database, settings, delegation, cast(Any, client), cancel=True
    ) is True
    payload = client.execution_sync_control.call_args.args[0]
    assert payload["run_id"] == str(first_run_id), "必须使用 Mission 长期执行锚点"
    assert payload["owner"] == f"mission-{mission_id}"
    assert payload["owner_generation"] == 1
    assert payload["control_version"] == expected_version


async def test_idle_mission_keeps_bounded_review_then_declares_needs_user(
    database, settings, monkeypatch
):
    """P1：纯无后台工作的空 Mission 直接进入 needs_user；存在异步 WorkItem 时至多 1 次 no_work 复核后进入 needs_user。"""
    monkeypatch.setattr("agent_workbench.domain.missions.IDLE_REVIEW_DELAYS", (0.01,))
    # 1) 纯空 Mission（无 Worker / WorkItem）自然结束：不再生成虚假 no_work 自唤醒。
    _, empty_run_id, empty_mission_id = await _make_mission(database)
    await _finalize_stage(database, settings, empty_run_id)
    async with database.session() as db:
        empty_mission = await db.get(MissionRow, empty_mission_id)
        assert empty_mission is not None
        assert empty_mission.main_state == "needs_user"
        assert empty_mission.idle_rounds == 0
        assert empty_mission.next_review_at is None
    assert await dispatch_due_missions(database) == []

    # 2) 存在后台异步工作（如预算耗尽的 WorkItem）：保留 IDLE_REVIEW_LIMIT 次有界复核，然后进入 needs_user。
    session_id, run_id, mission_id = await _make_mission(database)
    async with database.transaction() as db:
        db.add(
            WorkItemRow(
                id=uuid4(),
                mission_id=mission_id,
                session_id=session_id,
                objective="blocked-async-item",
                origin_kind="worker",
                idempotency_key=f"idle-item-{uuid4()}",
                request_digest="a" * 64,
                state="queued",
                budget_state="exhausted",
                operations_used=1,
                max_operations=1,
            )
        )
    await _finalize_stage(database, settings, run_id)
    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        assert mission is not None
        assert mission.idle_rounds == 1
        events = list(
            (
                await db.scalars(
                    select(MissionEventRow).where(MissionEventRow.mission_id == mission_id)
                )
            ).all()
        )
        assert [event.kind for event in events] == ["no_work"]

    rounds = 1
    while rounds < IDLE_REVIEW_LIMIT:
        await _idle_cycle(database, settings, mission_id)
        rounds += 1
        async with database.session() as db:
            mission = await db.get(MissionRow, mission_id)
            assert mission is not None
            assert mission.idle_rounds == rounds

    # 轮次用尽后的下一次空闲结算必须显式说明"需要用户输入"，而不是继续静默。
    await _idle_cycle(database, settings, mission_id)

    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        assert mission is not None
        assert mission.status == "active"
        assert mission.main_state == "needs_user"
        assert mission.next_review_at is None
        stalled = (
            await db.scalars(
                select(EventRow).where(
                    EventRow.payload["scope"].astext == "mission",
                    EventRow.payload["main_state"].astext == "needs_user",
                )
            )
        ).all()
        assert stalled, "进入 needs_user 必须留下可见事件，不能无提示静默"
    assert await dispatch_due_missions(database) == []


def test_standard_assembly_always_delivers_mission_events(settings):
    """P1-1：事件交付不依赖 delegate_task 是否存在。"""
    standard = build_tools(ToolSelection(ultra=False))
    assert "delegate_task" not in {item.name for item in standard}
    middleware = build_agent_middleware(
        ScriptedChatModel(responses=[final_text("你好")]),
        ModelBinding(profile()),
        settings,
        standard,
        default_price_catalog(),
    )
    assert any(isinstance(item, CollaborationMiddleware) for item in middleware)


async def test_standard_mode_checkpoint_delivery_of_mission_event(database, settings):
    session_id, run_id, mission_id = await _make_mission(database, execution_mode="standard")
    async with database.transaction() as db:
        mission = await db.get(MissionRow, mission_id)
        assert mission is not None
        event = await record_event(
            db, mission, kind="worker_finding", payload={"summary": "standard mode delivery"}
        )
    box = toolbox(database, settings, SimpleNamespace(session_id=session_id, run_id=run_id))
    from langgraph.runtime import Runtime

    from agent_workbench.agent.context import RunContext

    update = await CollaborationMiddleware().abefore_model(
        {"messages": []}, Runtime(context=RunContext(toolbox=box))
    )
    assert update is not None
    assert update["messages"][0].id == f"mission-event:{event.id}"
    assert str(event.id) in update["mission_delivery_ids"]
