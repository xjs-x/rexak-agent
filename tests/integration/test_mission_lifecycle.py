"""Mission/Main/Worker 生命周期：真实 PostgreSQL；外部目标流量为零。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime
from sqlalchemy import delete, func, select, update

from agent_workbench.agent.context import RunContext
from agent_workbench.agent.middleware.collaboration import CollaborationMiddleware
from agent_workbench.api.app import create_app
from agent_workbench.contracts.collaboration import WorkerFindingRequest
from agent_workbench.contracts.delegation import DelegationInput
from agent_workbench.contracts.enums import CommandKind, CompletionReason, RunStatus
from agent_workbench.domain.agent_delegations import DelegationManager
from agent_workbench.domain.collaboration import CollaborationService
from agent_workbench.domain.missions import (
    confirm_checkpoint_deliveries,
    create_for_run,
    decide,
    dispatch_due_missions,
    record_event,
    synchronize_run_state,
)
from agent_workbench.domain.run_state import create_run, set_run_status
from agent_workbench.domain.worker_evidence import guard
from agent_workbench.persistence.repositories import SessionRepository
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    MissionEventRow,
    MissionRow,
    RunRow,
    SessionRow,
    ToolOperationRow,
    WorkItemRow,
)
from agent_workbench.runtime.commands import submit_control
from agent_workbench.runtime.recovery import recover_stale_runs
from agent_workbench.runtime.runner import AgentRunner
from tests.integration.test_instruction_scope import create_task
from tests.integration.test_ultra_collaboration import toolbox
from tests.integration.test_ultra_delegations import LocalWorker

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


async def make_mission(database, settings, *, workers: int = 0):
    async with database.transaction() as db:
        parent = await SessionRepository(db).create(
            project_id=None,
            title="Mission lifecycle fixture",
            scope_snapshot={},
            policy_snapshot={},
            execution_mode="ultra",
        )
        run = await create_run(
            db,
            session_id=parent.id,
            objective="长期目标独立于本轮 Main",
            provider_id="mock",
            model_name="mock",
            config_snapshot={},
        )
        mission = await create_for_run(db, run, run.objective)
        run.status = "running"
        run.owner = "test-owner"
        run.owner_generation = 1
        run.lease_until = datetime.now(UTC) + timedelta(minutes=5)
        rows = []
        for index in range(workers):
            worker = AgentDelegationRow(
                id=uuid4(),
                mission_id=mission.id,
                parent_session_id=parent.id,
                parent_run_id=run.id,
                parent_tool_call_id=f"delegate-{index}",
                request_digest=f"{index}" * 64,
                objective=f"Worker {index}",
                context_id=uuid4(),
                context_refs=[],
                handoff_snapshot={
                    "evidence_access": "session_read_v1",
                    "collaboration_access": "collaboration_v1",
                },
                authorization_snapshot={
                    "owner_generation": 1,
                    "control_version": 0,
                    "mission_id": str(mission.id),
                    "mission_owner_generation": mission.execution_owner_generation,
                    "mission_control_version": mission.execution_control_version,
                    "tool_allowlist": ["report_finding"],
                    "executor_access": False,
                },
                state="working",
                summary="",
                a2a_task_id=f"task-{uuid4()}",
                worker_id=str(uuid4()),
                cancel_requested=False,
            )
            db.add(worker)
            rows.append(worker)
        await db.flush()
        return (parent.id, run.id, mission.id, [row.id for row in rows])


async def activate_run(database, run_id: UUID) -> None:
    async with database.transaction() as db:
        run = await db.get(RunRow, run_id, populate_existing=True)
        assert run is not None
        if run.status != "running":
            await set_run_status(db, run_id=run_id, target=RunStatus.RUNNING)
        run.owner = "test-owner"
        run.owner_generation += 1
        run.lease_until = datetime.now(UTC) + timedelta(minutes=5)


async def finalize_sleep(database, settings, run_id: UUID):
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    status = await runner._finalize(
        run_id,
        RunStatus.COMPLETED,
        detail="",
        completion_reason=CompletionReason.MODEL_FINISHED,
        expected_generation=1,
        expected_control_version=0,
    )
    assert status is RunStatus.COMPLETED
    return runner


async def test_a_main_sleep_does_not_cancel_worker_or_revoke_mission_authority(database, settings):
    session_id, run_id, mission_id, worker_ids = await make_mission(database, settings, workers=1)
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    async with database.session() as db:
        run = await db.get(RunRow, run_id)
        await runner._archive_final_response(run, AIMessage(content="本阶段回答", id="stage-answer"))
    await finalize_sleep(database, settings, run_id)

    async with database.session() as db:
        parent = await db.get(SessionRow, session_id)
        run = await db.get(RunRow, run_id)
        mission = await db.get(MissionRow, mission_id)
        worker = await db.get(AgentDelegationRow, worker_ids[0])
        assert run.status == "completed" and run.owner is None
        assert mission.status == "active" and mission.main_state == "sleeping"
        assert worker.state == "working" and not worker.cancel_requested
        guard(parent, run, worker, settings, mission)
        mission.execution_control_version += 1
        with pytest.raises(Exception, match="控制版本失效"):
            guard(parent, run, worker, settings, mission)


async def test_b_important_finding_wakes_main_and_retrieves_original_source(
    database, settings, monkeypatch
):
    session_id, run_id, _, worker_ids = await make_mission(database, settings, workers=1)
    await finalize_sleep(database, settings, run_id)
    async with database.session() as db:
        worker = await db.get(AgentDelegationRow, worker_ids[0])
        request = WorkerFindingRequest(
            task_id=worker.a2a_task_id,
            worker_id=UUID(worker.worker_id),
            context_id=worker.context_id,
            tool_call_id="finding-1",
            summary="需要 Main 关注的候选发现",
            background="保留 Worker 原始来源",
        )
    service = CollaborationService(database, settings)

    async def authenticated(*_args):
        return None

    monkeypatch.setattr(service, "authenticate", authenticated)
    receipt = await service.report(worker_ids[0], request, "not-used-by-this-transport-mock")
    assert receipt["status"] == "persisted"
    awakened = await dispatch_due_missions(database)
    assert len(awakened) == 1 and awakened[0] != run_id

    async with database.session() as db:
        event = await db.get(MissionEventRow, UUID(receipt["event_id"]))
        new_run = await db.get(RunRow, awakened[0])
        assert event.kind == "worker_finding" and event.claimed_run_id == new_run.id
        assert event.payload["summary"] == "需要 Main 关注的候选发现"
        assert event.payload["delegation_id"] == str(worker_ids[0])
        assert event.payload["context_id"] == str(request.context_id)
    restored = await DelegationManager(database, settings, session_id, new_run.id).read(worker_ids[0])
    assert restored.id == worker_ids[0] and restored.context_id == request.context_id


async def test_c_concurrent_events_create_only_one_main_run_without_losing_events(database, settings):
    _, run_id, mission_id, worker_ids = await make_mission(database, settings, workers=2)
    await finalize_sleep(database, settings, run_id)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, mission_id)
        for worker_id in worker_ids:
            await record_event(
                db,
                mission,
                kind="worker_finding",
                source_delegation_id=worker_id,
                payload={"delegation_id": str(worker_id), "summary": "parallel"},
            )
    await asyncio.gather(*(dispatch_due_missions(database) for _ in range(8)))
    async with database.session() as db:
        runs = list((await db.scalars(select(RunRow).where(RunRow.mission_id == mission_id))).all())
        active = [run for run in runs if run.status != "completed"]
        events = list((await db.scalars(select(MissionEventRow).where(MissionEventRow.mission_id == mission_id))).all())
        assert len(runs) == 2 and len(active) == 1
        assert len(events) == 2
        assert {event.claimed_run_id for event in events} == {active[0].id}
        assert all(event.delivered_at is None for event in events)


async def test_d_restart_recovers_pending_event_worker_and_operation_without_replay(database, settings):
    _, run_id, mission_id, worker_ids = await make_mission(database, settings, workers=1)
    operation_id = uuid4()
    async with database.transaction() as db:
        mission = await db.get(MissionRow, mission_id)
        await record_event(
            db,
            mission,
            kind="worker_finding",
            source_delegation_id=worker_ids[0],
            payload={"summary": "restart delivery", "delegation_id": str(worker_ids[0])},
        )
        db.add(ToolOperationRow(
            operation_id=operation_id,
            session_id=mission.session_id,
            run_id=run_id,
            tool_call_id="worker-operation",
            tool_name="pi.bash",
            request_digest="a" * 64,
            effect_class="side_effecting",
            status="running",
            execution_context={"agent_delegation_id": str(worker_ids[0]), "parent_worker_operation": True},
        ))
    await finalize_sleep(database, settings, run_id)
    assert await recover_stale_runs(database, settings, only_run_id=run_id) == []
    awakened = await dispatch_due_missions(database)
    assert len(awakened) == 1
    await activate_run(database, awakened[0])
    async with database.transaction() as db:
        run = await db.get(RunRow, awakened[0])
        run.lease_until = datetime.now(UTC) - timedelta(seconds=1)
    assert await recover_stale_runs(database, settings, only_run_id=awakened[0]) == [awakened[0]]
    assert await dispatch_due_missions(database) == []

    async with database.session() as db:
        operation = await db.get(ToolOperationRow, operation_id)
        worker = await db.get(AgentDelegationRow, worker_ids[0])
        event = await db.scalar(select(MissionEventRow).where(MissionEventRow.mission_id == mission_id))
        assert operation.status == "running" and operation.operation_id == operation_id
        assert worker.state == "working" and worker.a2a_task_id is not None
        assert event.delivered_at is None
        operation_count = await db.scalar(
            select(func.count()).select_from(ToolOperationRow).where(ToolOperationRow.run_id == run_id)
        )
        assert operation_count == 1
    async with database.transaction() as db:
        await set_run_status(db, run_id=awakened[0], target=RunStatus.QUEUED)
    await activate_run(database, awakened[0])
    box = toolbox(
        database,
        settings,
        SimpleNamespace(session_id=mission.session_id, run_id=awakened[0]),
    )
    context = RunContext(toolbox=box)
    middleware = CollaborationMiddleware()
    first = await middleware.abefore_model({"messages": []}, Runtime(context=context))
    replay = await middleware.abefore_model({"messages": []}, Runtime(context=context))
    assert first is not None and first == replay
    assert first["messages"][0].id == f"mission-event:{event.id}"
    committed = {
        "messages": first["messages"],
        "mission_delivery_ids": first["mission_delivery_ids"],
    }
    # 图状态已提交、业务回执尚未写：重放游标不重复注入，数据库仍保留待确认事件。
    assert await middleware.abefore_model(cast(Any, committed), Runtime(context=context)) is None
    async with database.session() as db:
        event = await db.get(MissionEventRow, event.id)
        assert event.delivered_at is None
        parent = await db.get(SessionRow, mission.session_id)
        run = await db.get(RunRow, awakened[0])
        assert parent is not None and run is not None
    saved = SimpleNamespace(checkpoint={"channel_values": committed | {"active_run_id": str(run.id)}})
    runtime = cast(Any, SimpleNamespace(checkpointer=SimpleNamespace(aget_tuple=AsyncMock(return_value=saved))))
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    await runner._confirm_mission_deliveries(runtime, parent, run)
    async with database.transaction() as db:
        run = await db.get(RunRow, awakened[0])
        await set_run_status(db, run_id=run.id, target=RunStatus.COMPLETED)
        await synchronize_run_state(db, run, RunStatus.COMPLETED)
    assert await dispatch_due_missions(database) == []
    async with database.session() as db:
        event = await db.scalar(select(MissionEventRow).where(MissionEventRow.mission_id == mission_id))
        assert event.delivered_at is not None and event.delivery_run_id == awakened[0]
        scoped_operations = await db.scalar(
            select(func.count()).select_from(ToolOperationRow).where(ToolOperationRow.run_id == run_id)
        )
        assert scoped_operations == 1


async def test_e_main_explicit_completion_settles_remaining_workers(database, settings):
    _, run_id, mission_id, worker_ids = await make_mission(database, settings, workers=1)
    async with database.transaction() as db:
        run = await db.get(RunRow, run_id)
        await decide(db, run=run, action="complete", reason="用户目标已由 Main 判断达成", decision_ref="call-complete")
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    snapshot = SimpleNamespace(
        next=(),
        values={
            "active_run_id": str(run_id),
            "dispatch_control_version": 0,
            "messages": [AIMessage(content="长期目标已完成", id="mission-complete-answer")],
        },
    )
    runtime = SimpleNamespace(graph=SimpleNamespace(aget_state=AsyncMock(return_value=snapshot)))
    resolved, reason = await runner._resolve_after_segment(
        cast(Any, runtime), run, cast(Any, SimpleNamespace(thread_id=f"mission-{mission_id}")), cast(Any, None)
    )
    assert resolved is RunStatus.COMPLETED and reason is CompletionReason.GOAL_ANSWERED
    await runner._finalize(
        run_id,
        RunStatus.COMPLETED,
        detail="",
        completion_reason=CompletionReason.GOAL_ANSWERED,
        expected_generation=1,
        expected_control_version=0,
    )
    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        worker = await db.get(AgentDelegationRow, worker_ids[0])
        run = await db.get(RunRow, run_id)
        assert mission.status == "completed" and mission.decision_ref == "call-complete"
        assert mission.main_state == "completed" and mission.completed_at is not None
        assert worker.cancel_requested and worker.state == "cancel_requested"
        assert run.status == "completed" and run.completion_reason == "goal_answered"


async def test_f_user_cancels_sleeping_mission_and_preserves_history(database, settings, monkeypatch):
    _, run_id, mission_id, worker_ids = await make_mission(database, settings, workers=1)
    await finalize_sleep(database, settings, run_id)
    async with database.transaction() as db:
        run = await db.get(RunRow, run_id)
        receipt = await submit_control(
            db,
            run=run,
            kind=CommandKind.CANCEL,
            idempotency_key="mission-cancel-1",
        )
        assert receipt.created
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")

    async def confirmed(_run):
        return True

    monkeypatch.setattr(runner, "_cancel_active_jobs", confirmed)
    await runner._settle_inactive_missions()
    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        run = await db.get(RunRow, run_id)
        worker = await db.get(AgentDelegationRow, worker_ids[0])
        assert mission.status == "cancelled" and mission.main_state == "cancelled"
        assert run.status == "completed" and run.completion_reason == "model_finished"
        assert worker.cancel_requested and worker.state == "cancel_requested"
        assert run.objective == "长期目标独立于本轮 Main"


async def test_pause_settles_without_mutating_old_run_then_resume_wakes_main(
    database, settings, monkeypatch
):
    _, run_id, mission_id, worker_ids = await make_mission(database, settings, workers=1)
    await finalize_sleep(database, settings, run_id)
    async with database.transaction() as db:
        run = await db.get(RunRow, run_id)
        await submit_control(
            db,
            run=run,
            kind=CommandKind.PAUSE,
            idempotency_key="mission-pause-1",
        )
    runner = AgentRunner(database=database, settings=settings, owner="test-owner")
    monkeypatch.setattr(runner, "_cancel_active_jobs", AsyncMock(return_value=True))
    await runner._settle_inactive_missions()
    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        old_run = await db.get(RunRow, run_id)
        assert mission.status == "paused" and mission.main_state == "paused"
        assert old_run.status == "completed"
        assert await dispatch_due_missions(database) == []

    # 与公开 Mission 控制入口使用同一持久命令和等待条件事件。
    async with database.transaction() as db:
        mission = await db.get(MissionRow, mission_id)
        old_run = await db.get(RunRow, run_id)
        receipt = await submit_control(
            db,
            run=old_run,
            kind=CommandKind.RESUME,
            idempotency_key="mission-resume-1",
        )
        mission.status = "active"
        mission.main_state = "queued"
        mission.idle_signature = None
        await record_event(
            db,
            mission,
            kind="wait_condition",
            payload={"reason": "user_resumed", "command_id": str(receipt.command_id)},
        )
    awakened = await dispatch_due_missions(database)
    assert len(awakened) == 1 and awakened[0] != run_id
    async with database.session() as db:
        old_run = await db.get(RunRow, run_id)
        worker = await db.get(AgentDelegationRow, worker_ids[0])
        mission = await db.get(MissionRow, mission_id)
        event = await db.scalar(select(MissionEventRow).where(MissionEventRow.mission_id == mission_id))
        assert old_run.status == "completed"
        assert worker.cancel_requested  # 恢复不伪造已停止 Worker 仍在执行。
        assert mission.execution_control_version == 1
        assert event.payload["reason"] == "user_resumed" and event.claimed_run_id == awakened[0]


async def test_public_mission_control_http_supports_sleeping_standard_session(
    database, settings, unique_name, monkeypatch
):
    from agent_workbench.domain.missions import for_run

    with TestClient(create_app()) as client:
        _, run_id, headers = create_task(client, unique_name)
        await activate_run(database, run_id)
        await finalize_sleep(database, settings, run_id)
        async with database.session() as db:
            mission = await for_run(db, run_id)
            assert mission is not None
            mission_id = mission.id
        url = f"/api/missions/{mission_id}/control"
        paused = client.post(
            url,
            headers={**headers, "Idempotency-Key": f"http-pause-{mission_id}"},
            json={"action": "pause"},
        )
        assert paused.status_code == 202, paused.text
        assert paused.json()["mission"]["status"] == "paused"
        assert paused.json()["mission"]["main_state"] == "pausing"
        repeated = client.post(
            url,
            headers={**headers, "Idempotency-Key": f"http-pause-{mission_id}"},
            json={"action": "pause"},
        )
        assert repeated.status_code == 202
        assert repeated.json()["command_id"] == paused.json()["command_id"]

        runner = AgentRunner(database=database, settings=settings, owner="test-owner")
        monkeypatch.setattr(runner, "_cancel_active_jobs", AsyncMock(return_value=True))
        await runner._settle_inactive_missions()
        resumed = client.post(
            url,
            headers={**headers, "Idempotency-Key": f"http-resume-{mission_id}"},
            json={"action": "resume"},
        )
        assert resumed.status_code == 202, resumed.text
        assert resumed.json()["mission"]["status"] == "active"
        assert resumed.json()["active_run_id"] is None
    awakened = await dispatch_due_missions(database)
    assert len(awakened) == 1 and awakened[0] != run_id


async def test_g_idle_mission_gets_one_review_without_infinite_wakeup(database, settings):
    session_id, run_id, mission_id, _ = await make_mission(database, settings)
    async with database.transaction() as db:
        db.add(
            WorkItemRow(
                id=uuid4(),
                mission_id=mission_id,
                session_id=session_id,
                objective="async-review-item",
                origin_kind="worker",
                idempotency_key=f"idle-item-{uuid4()}",
                request_digest="a" * 64,
                state="queued",
                budget_state="exhausted",
                operations_used=1,
                max_operations=1,
            )
        )
    await finalize_sleep(database, settings, run_id)
    async with database.session() as db:
        event = await db.scalar(select(MissionEventRow).where(MissionEventRow.mission_id == mission_id))
        assert event.kind == "no_work"
    awakened = await dispatch_due_missions(database)
    assert len(awakened) == 1
    await activate_run(database, awakened[0])
    async with database.transaction() as db:
        run = await db.get(RunRow, awakened[0])
        await confirm_checkpoint_deliveries(db, run, {str(event.id)})
    await finalize_sleep(database, settings, awakened[0])
    assert await dispatch_due_missions(database) == []
    assert await dispatch_due_missions(database) == []
    async with database.session() as db:
        assert await db.scalar(select(func.count()).select_from(RunRow).where(RunRow.mission_id == mission_id)) == 2
        assert await db.scalar(select(func.count()).select_from(MissionEventRow).where(MissionEventRow.kind == "no_work")) == 1


async def test_main_scheduled_review_is_persistent_and_deduped(database, settings):
    _, run_id, mission_id, _ = await make_mission(database, settings)
    async with database.transaction() as db:
        run = await db.get(RunRow, run_id)
        await decide(
            db,
            run=run,
            action="sleep",
            reason="主动回顾",
            decision_ref="call-review",
            review_in_seconds=0.2,
        )
    await finalize_sleep(database, settings, run_id)
    assert await dispatch_due_missions(database) == []
    await asyncio.sleep(0.22)
    first, second = await asyncio.gather(dispatch_due_missions(database), dispatch_due_missions(database))
    assert len(set(first + second)) == 1
    async with database.session() as db:
        mission = await db.get(MissionRow, mission_id)
        events = list((await db.scalars(select(MissionEventRow).where(MissionEventRow.mission_id == mission_id))).all())
        assert mission.next_review_at is None
        assert [event.kind for event in events] == ["review_due"]
        assert events[0].claimed_run_id in set(first + second)


@pytest.fixture
def mission_local_worker(settings, database, tmp_path):
    worker = LocalWorker(settings, tmp_path / "mission-worker.log")
    worker.start(delay=1)
    try:
        yield worker
    finally:
        worker.stop()
        worker.log.close()


async def test_real_process_worker_finishes_during_main_sleep_and_wakes_mission(
    database, mission_local_worker
):
    settings = mission_local_worker.settings
    _, run_id, mission_id, _ = await make_mission(database, settings)
    async with database.session() as db:
        run = await db.get(RunRow, run_id)
        session_id = run.session_id
    manager = DelegationManager(database, settings, session_id, run_id)
    delegated = await manager.delegate(
        "real-mission-worker",
        DelegationInput(objective="Main 休眠期间完成独立工作"),
        owner="test-owner",
        generation=1,
        control_version=0,
    )
    await finalize_sleep(database, settings, run_id)
    current = delegated
    for _ in range(100):
        current = await manager.refresh(delegated.id)
        if current.state == "completed":
            break
        assert current.state != "cancel_requested"
        await asyncio.sleep(0.1)
    assert current.state == "completed" and not current.cancel_requested
    async with database.session() as db:
        completed_events = list(
            (
                await db.scalars(
                    select(MissionEventRow).where(
                        MissionEventRow.mission_id == mission_id,
                        MissionEventRow.kind == "worker_completed",
                    )
                )
            ).all()
        )
        old_run = await db.get(RunRow, run_id)
    # 普通 Worker 完成只进入持久记录，不逐任务唤醒 Main。
    assert completed_events == []
    assert old_run.status == "completed"
    assert current.result_artifact_id is not None
    # 全部工作静止后有一次空闲复核；它不是"某个任务完成"的逐项通知。
    awakened = await dispatch_due_missions(database)
    assert len(awakened) == 1 and awakened[0] != run_id
    async with database.session() as db:
        review = await db.scalar(
            select(MissionEventRow).where(
                MissionEventRow.mission_id == mission_id,
                MissionEventRow.kind == "no_work",
            )
        )
        assert review is not None and review.claimed_run_id == awakened[0]
