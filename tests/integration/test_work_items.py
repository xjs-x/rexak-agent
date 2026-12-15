"""Work Item 生命周期、执行尝试身份、预算与恢复边界。

真实 PostgreSQL；Worker 工具通道使用真实签名与授权检查。
A2A 传输在多数用例中由确定性替身驱动；**真实 Executor 动作**由单独的
`real_executor` 用例证明，二者不互相冒充。
"""

from __future__ import annotations

import asyncio
import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from a2a.types import Artifact, Part, Task, TaskState
from google.protobuf.json_format import ParseDict
from sqlalchemy import delete, func, select, update

from agent_workbench.contracts.enums import ErrorCode, RunStatus
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.worker_tools import WorkerToolRequest
from agent_workbench.domain import work_items
from agent_workbench.domain.agent_delegations import DelegationManager
from agent_workbench.domain.missions import (
    create_for_run,
    decide,
    dispatch_due_missions,
    synchronize_run_state,
)
from agent_workbench.domain.run_state import create_run, set_run_status
from agent_workbench.domain.worker_tools import WorkerToolService, tool_signature
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.execution.a2a_worker import A2AWorkerClient, WorkerUnavailable
from agent_workbench.execution.client import ExecutorClient
from agent_workbench.persistence.repositories import ArtifactRepository, SessionRepository
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    MissionEventRow,
    MissionRow,
    RunRow,
    WorkItemRow,
)
from agent_workbench.runtime.work_items import reserve_attempt, start_ready_work_items
from tests.integration.test_ultra_collaboration import toolbox
from tests.integration.test_ultra_delegations import TOKEN
from tests.support.pi_executor import PiFakeExecutor

pytestmark = pytest.mark.integration
WORKER_ID = uuid4()


@pytest.fixture(autouse=True)
async def isolate_work_items(database):
    async def clear() -> None:
        async with database.transaction() as db:
            await db.execute(delete(MissionEventRow))
            await db.execute(update(AgentDelegationRow).values(mission_id=None, work_item_id=None))
            await db.execute(update(RunRow).values(mission_id=None))
            await db.execute(delete(MissionRow))

    await clear()
    yield
    await clear()


async def make_mission(database) -> SimpleNamespace:
    async with database.transaction() as db:
        parent = await SessionRepository(db).create(
            project_id=None,
            title="Work item fixture",
            scope_snapshot={},
            policy_snapshot={},
            execution_mode="ultra",
        )
        run = await create_run(
            db,
            session_id=parent.id,
            objective="长期目标：让 Worker 自主推进新方向",
            provider_id="mock",
            model_name="mock",
            config_snapshot={"execution_mode": "ultra"},
        )
        mission = await create_for_run(db, run, run.objective)
        run.status, run.owner, run.owner_generation = "running", "test-owner", 1
        run.lease_until = datetime.now(UTC) + timedelta(minutes=5)
        worker = _delegation(mission, run, parent.id, "T1 Worker")
        db.add(worker)
        await db.flush()
        return SimpleNamespace(
            session_id=parent.id,
            first_run_id=run.id,
            mission_id=mission.id,
            worker_id=worker.id,
        )


def _delegation(mission: MissionRow, run: RunRow, session_id: UUID, objective: str) -> AgentDelegationRow:
    return AgentDelegationRow(
        id=uuid4(),
        mission_id=mission.id,
        parent_session_id=session_id,
        parent_run_id=run.id,
        parent_tool_call_id=f"delegate-{uuid4()}",
        request_digest=uuid4().hex * 2,
        objective=objective,
        context_id=uuid4(),
        context_refs=[],
        handoff_snapshot={
            "evidence_access": "session_read_v1",
            "collaboration_access": "collaboration_v1",
            "execution_access": "pi_tools_v1",
        },
        authorization_snapshot={
            "owner_generation": 1,
            "control_version": 0,
            "mission_id": str(mission.id),
            "mission_owner_generation": mission.execution_owner_generation,
            "mission_control_version": mission.execution_control_version,
            "tool_allowlist": [
                "read",
                "bash",
                "write",
                "list_evidence",
                "read_evidence",
                "report_finding",
                "work_item",
            ],
            "executor_access": True,
        },
        state="working",
        summary="",
        a2a_task_id=f"task-{uuid4()}",
        worker_id=str(WORKER_ID),
        cancel_requested=False,
    )


async def sleep_main(database, fixture: SimpleNamespace) -> None:
    async with database.transaction() as db:
        run = await db.get(RunRow, fixture.first_run_id)
        assert run is not None
        await set_run_status(db, run_id=run.id, target=RunStatus.COMPLETED)
        await synchronize_run_state(db, run, RunStatus.COMPLETED)
        run.owner, run.lease_until = None, None


def patch_transport(database, monkeypatch) -> dict[UUID, dict[str, Any]]:
    records: dict[UUID, dict[str, Any]] = {}

    async def lookup(_self, request_id):
        if request_id in records:
            return records[request_id]
        # 未显式登记的委派按数据库中的持久身份回应；这正是控制端校验的来源。
        async with database.session() as db:
            row = await db.get(AgentDelegationRow, request_id)
        if row is None or not row.a2a_task_id or not row.worker_id or not row.context_id:
            return None
        return {
            "phase": "running",
            "task_id": row.a2a_task_id,
            "worker_id": row.worker_id,
            "task": {"contextId": str(row.context_id)},
        }

    monkeypatch.setattr(A2AWorkerClient, "lookup", lookup)
    return records


async def register(database, records: dict[UUID, dict[str, Any]], delegation_id: UUID) -> None:
    async with database.session() as db:
        row = await db.get(AgentDelegationRow, delegation_id)
        assert row is not None
        assert row.a2a_task_id is not None and row.worker_id is not None
        records[delegation_id] = {
            "phase": "running",
            "task_id": row.a2a_task_id,
            "worker_id": row.worker_id,
            "task": {"contextId": str(row.context_id)},
        }


async def worker_call(
    database,
    settings,
    delegation_id: UUID,
    *,
    tool: str,
    phase: str,
    call_id: str,
    arguments: dict[str, Any] | None = None,
    step: int = 0,
    executor: Any = None,
    service_settings: dict[str, Any] | None = None,
    work_item_id: UUID | None = None,
    result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    async with database.session() as db:
        row = await db.get(AgentDelegationRow, delegation_id)
        assert row is not None and row.a2a_task_id and row.worker_id and row.context_id
        task_id, worker_id, context_id = row.a2a_task_id, UUID(row.worker_id), row.context_id
    overrides = {"ultra_worker_token": TOKEN, **(service_settings or {})}
    service = WorkerToolService(
        database,
        settings.model_copy(update=overrides),
        cast(ExecutorClient, executor),
    )
    value = WorkerToolRequest(
        task_id=task_id,
        worker_id=worker_id,
        context_id=context_id,
        tool_call_id=call_id,
        tool=cast(Any, tool),
        phase=cast(Any, phase),
        arguments=arguments or {},
        step=step,
        work_item_id=work_item_id,
        result=result,
    )
    return await service.handle(delegation_id, value, tool_signature(TOKEN, delegation_id, value))


def make_task(
    request_id: UUID,
    *,
    context_id: UUID,
    state: TaskState = TaskState.TASK_STATE_WORKING,
    result: dict[str, Any] | None = None,
) -> Task:
    task = Task(id=f"task-{request_id}", context_id=str(context_id))
    task.status.state = state
    task.metadata.update({"request_id": str(request_id), "worker_id": str(WORKER_ID)})
    if result is not None:
        part = Part(media_type="application/json")
        ParseDict(result, part.data)
        artifact = Artifact(artifact_id=f"artifact-{uuid4()}", name="result")
        artifact.parts.append(part)
        task.artifacts.append(artifact)
    return task


def worker_result(attempt_id: UUID, context_id: UUID, summary: str = "done") -> dict[str, Any]:
    return {
        "task_id": f"task-{attempt_id}",
        "status": "completed",
        "summary": summary,
        "observations": [],
        "evidence_refs": [],
        "evidence_reads": [],
        "output_refs": [],
        "unresolved_questions": [],
        "suggested_next_steps": [],
        "context_id": str(context_id),
    }


async def _attempt_parent(database, attempt_id: UUID) -> UUID:
    async with database.session() as db:
        run_id = await db.scalar(
            select(AgentDelegationRow.parent_run_id).where(AgentDelegationRow.id == attempt_id)
        )
    assert run_id is not None
    return run_id


async def _artifact(db: Any, settings, session_id: UUID, content: bytes, label: str) -> UUID:
    stored = ArtifactStore(settings).write_bytes(content, media_type="text/plain")
    return (
        await ArtifactRepository(db).create(
            artifact_id=uuid4(),
            sha256=stored.sha256,
            byte_size=stored.byte_size,
            media_type=stored.media_type,
            relative_key=stored.relative_key,
            session_id=session_id,
            source_operation_id=None,
            sensitivity="internal",
            availability="available",
            captured_at=stored.captured_at,
            captured_by_identity=f"test:{label}",
            summary=label,
        )
    ).id


def attempt_settings(settings):
    """让 A2A 客户端能构造出来（真正传输仍由替身接管）。"""
    return settings.model_copy(
        update={
            "ultra_worker_token": TOKEN,
            "ultra_worker_url": "http://127.0.0.1:9",
        }
    )


async def _create_t2(
    database,
    settings,
    fixture,
    *,
    call_id="t2-create",
    service_settings: dict[str, Any] | None = None,
    **arguments,
) -> dict[str, Any]:
    payload = {"action": "create", "objective": "整理并核对 T1 留下的证据", **arguments}
    return await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id=call_id,
        arguments=payload,
        service_settings=service_settings,
    )


async def test_worker_creates_formal_work_item_while_main_sleeps(
    database, settings, monkeypatch
):
    """C：Worker 自主提出 T2，不需要 Main 审批，也不需要 Main 存活。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    async with database.transaction() as db:
        artifact = await _artifact(db, settings, fixture.session_id, b"raw evidence", "wi-evidence")
    await sleep_main(database, fixture)

    created = await _create_t2(
        database,
        settings,
        fixture,
        evidence_refs=[str(artifact)],
        notify_main_on_completion=True,
    )
    assert created["ok"] is True and created["created"] is True
    item = created["work_item"]
    assert item["state"] == "claimed" and item["claim_version"] == 1
    assert item["origin_delegation_id"] == str(fixture.worker_id)
    assert item["evidence_refs"] == [str(artifact)]
    assert item["max_operations"] == settings.work_item_max_operations

    replay = await _create_t2(
        database,
        settings,
        fixture,
        evidence_refs=[str(artifact)],
        notify_main_on_completion=True,
    )
    assert replay["created"] is False and replay["work_item"]["id"] == item["id"]

    conflict = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id="t2-create",
        arguments={"action": "create", "objective": "同一个幂等键换了目标"},
    )
    assert conflict["ok"] is False and conflict["error"] == ErrorCode.IDEMPOTENCY_KEY_REUSED

    async with database.session() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None and mission.status == "active"
        assert (
            await db.scalar(
                select(func.count())
                .select_from(RunRow)
                .where(RunRow.mission_id == fixture.mission_id)
            )
            == 1
        ), "Worker 创建 T2 不得依赖 Main Run"


async def test_work_item_attempt_is_an_independent_execution_identity(
    database, settings, monkeypatch
):
    """E：T2 拥有独立执行尝试、上下文与结果；不记在 T1 名下。"""
    fixture = await make_mission(database)
    await sleep_main(database, fixture)
    records = patch_transport(database, monkeypatch)
    created = await _create_t2(database, settings, fixture, notify_main_on_completion=True)
    work_item_id = UUID(created["work_item"]["id"])
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        expected_anchor = mission.execution_run_id

    submitted: list[UUID] = []

    async def submit(_self, request_id, payload):
        submitted.append(request_id)
        async with database.session() as db:
            row = await db.get(AgentDelegationRow, request_id)
            assert row is not None
            context_id = row.context_id
        records[request_id] = {
            "phase": "running",
            "task_id": f"task-{request_id}",
            "worker_id": str(WORKER_ID),
            "task": {"contextId": str(context_id)},
        }
        return make_task(request_id, context_id=context_id)

    monkeypatch.setattr(A2AWorkerClient, "submit", submit)
    started = await start_ready_work_items(database, settings)
    assert len(started) == 1
    attempt_id = started[0]
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        t1 = await db.get(AgentDelegationRow, fixture.worker_id)
        item = await db.get(WorkItemRow, work_item_id)
        assert attempt is not None and t1 is not None and item is not None
        assert attempt.work_item_id == work_item_id
        assert attempt.id != t1.id
        assert attempt.context_id != t1.context_id
        assert attempt.parent_run_id == expected_anchor, "执行尝试必须使用 Mission 长期锚点"
        grant = attempt.authorization_snapshot["work_item_grant"]
        assert grant["work_item_id"] == str(work_item_id) and grant["attempt"] == 1
        assert item.state == "running"
        assert item.claimed_by_delegation_id == attempt.id
        assert item.attempt_count == 1
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        assert (
            attempt.authorization_snapshot["mission_control_version"]
            == mission.execution_control_version
        )
        attempt_context = attempt.context_id

    projected = await DelegationManager(
        database, settings, fixture.session_id, attempt.parent_run_id
    ).project_attempt(
        attempt_id,
        make_task(
            attempt_id,
            context_id=attempt_context,
            state=TaskState.TASK_STATE_COMPLETED,
            result=worker_result(attempt_id, attempt_context, "T2 独立完成：已核对证据"),
        ),
    )
    assert projected.state == "completed" and projected.result_artifact_id is not None
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        t1 = await db.get(AgentDelegationRow, fixture.worker_id)
        events = list(
            (
                await db.scalars(
                    select(MissionEventRow).where(MissionEventRow.mission_id == fixture.mission_id)
                )
            ).all()
        )
        assert item is not None and t1 is not None
        assert item.state == "completed"
        assert item.result_artifact_id == projected.result_artifact_id
        assert t1.state == "working" and t1.result_artifact_id is None
        assert t1.context_id != attempt_context
        payload = next(event.payload for event in events if event.kind == "work_item_result")
        assert payload["result_artifact_id"] == str(projected.result_artifact_id)
        assert payload["delegation_id"] == str(attempt_id)


async def test_zero_budget_queue_does_not_block_idle_review(database, settings, monkeypatch):
    """零额度排队记录是"登记但当前不可启动"，不能把 Mission 永久压成有工作。"""
    from agent_workbench.domain.missions import _schedule_idle_review

    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        mission.operations_budget = 0
    created = await _create_t2(
        database, settings, fixture, call_id="zero-budget",
        objective="零额度工作", claim=False,
    )
    item = created["work_item"]
    assert item["state"] == "queued" and item["budget_state"] == "exhausted"

    async with database.session() as db:
        assert await work_items.ready_for_attempt(db, limit=4) == []

    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        worker = await db.get(AgentDelegationRow, fixture.worker_id)
        assert mission is not None and worker is not None
        worker.state = "completed"
        worker.cancel_requested = False
        mission.main_state = "work_pending"
        # 测试会话默认不自动 flush：先提交终态，空闲判定才能看到真实槽位。
        await db.flush()
        await _schedule_idle_review(db, mission, fixture.first_run_id)
        assert mission.main_state in {"sleeping", "needs_user"}
        assert mission.idle_rounds >= 1, "存在不可启动记录时仍必须安排回顾来源"
    async with database.session() as db:
        events = list(
            (
                await db.scalars(
                    select(MissionEventRow).where(
                        MissionEventRow.mission_id == fixture.mission_id
                    )
                )
            ).all()
        )
        assert any(event.kind == "no_work" for event in events)


async def test_cross_mission_candidates_are_not_pre_truncated_by_one_mission(
    database, settings
):
    """大量满槽 Mission 的旧记录不得挤掉其他 Mission 的可运行工作。"""
    busy = await make_mission(database)
    quiet = await make_mission(database)
    base = datetime.now(UTC) - timedelta(hours=2)
    async with database.transaction() as db:
        for index in range(65):
            db.add(
                WorkItemRow(
                    id=uuid4(),
                    mission_id=busy.mission_id,
                    session_id=busy.session_id,
                    objective=f"busy-{index}",
                    origin_kind="worker",
                    origin_delegation_id=busy.worker_id,
                    idempotency_key=f"busy-{index}",
                    request_digest=f"{index:064x}",
                    state="queued",
                    claim_version=0,
                    max_operations=2,
                    operations_used=0,
                    budget_state="per_item",
                    max_attempts=2,
                    created_at=base + timedelta(seconds=index),
                )
            )
        quiet_item = WorkItemRow(
            id=uuid4(),
            mission_id=quiet.mission_id,
            session_id=quiet.session_id,
            objective="quiet-only",
            origin_kind="worker",
            origin_delegation_id=quiet.worker_id,
            idempotency_key="quiet-only",
            request_digest="f" * 64,
            state="queued",
            claim_version=0,
            max_operations=2,
            operations_used=0,
            budget_state="per_item",
            max_attempts=2,
            created_at=datetime.now(UTC),
        )
        db.add(quiet_item)
        await db.flush()
        quiet_id = quiet_item.id
    async with database.session() as db:
        candidates = await work_items.ready_for_attempt(db, limit=2)
    assert quiet_id in candidates, (
        "跨 Mission 轮转必须在每个 Mission 内取候选后再截断；"
        f"实际候选={candidates}"
    )


async def test_registration_survives_full_slots_and_starts_within_limit(
    database, settings, monkeypatch
):
    """登记与启动解耦：槽位满时新发现仍可登记，但不会越过并发上限执行。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    first = await _create_t2(
        database, settings, fixture, call_id="t2a", service_settings={"mission_work_item_slots": 1}
    )
    assert first["ok"] is True
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        db.add(
            AgentDelegationRow(
                id=uuid4(),
                mission_id=mission.id,
                work_item_id=UUID(first["work_item"]["id"]),
                parent_session_id=fixture.session_id,
                parent_run_id=fixture.first_run_id,
                parent_tool_call_id=f"slot-{uuid4()}",
                request_digest="c" * 64,
                objective="slot holder",
                context_id=uuid4(),
                context_refs=[],
                handoff_snapshot={
                    "evidence_access": "session_read_v1",
                    "collaboration_access": "collaboration_v1",
                },
                authorization_snapshot={
                    "executor_access": False,
                    "tool_allowlist": [],
                    "mission_id": str(mission.id),
                },
                state="working",
                summary="",
                cancel_requested=False,
            )
        )
        await db.flush()
    # 槽位已满：新的、有价值的工作仍然可以登记，只是暂时不能启动。
    registered = await _create_t2(
        database, settings, fixture, call_id="t2b", service_settings={"mission_work_item_slots": 1}
    )
    assert registered["ok"] is True and registered["created"] is True
    assert registered["work_item"]["state"] in {"queued", "claimed"}
    assert await start_ready_work_items(
        database, settings.model_copy(update={"mission_work_item_slots": 1})
    ) == []

    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        run = await db.get(RunRow, fixture.first_run_id)
        assert mission is not None and run is not None
        await decide(db, run=run, action="complete", reason="受控完赛", decision_ref="wi-complete")
    async with database.session() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None and mission.status == "completing"
    # Mission 关闭后，Worker 的授权在网关就被撤销，而不是让业务层"自以为还能创建"。
    with pytest.raises(ApiError, match=r"委派已停止|Mission"):
        await _create_t2(database, settings, fixture, call_id="t2c")

    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        mission.status = "paused"
    with pytest.raises(ApiError, match=r"委派已停止|Mission"):
        await _create_t2(database, settings, fixture, call_id="t2d")


async def test_concurrent_claim_has_exactly_one_winner(database, settings, monkeypatch):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    second_id: UUID
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        run = await db.get(RunRow, fixture.first_run_id)
        assert mission is not None and run is not None
        second = _delegation(mission, run, fixture.session_id, "T1 Worker B")
        db.add(second)
        await db.flush()
        second_id = second.id
    await sleep_main(database, fixture)
    created = await _create_t2(database, settings, fixture, call_id="t2-open", claim=False)
    work_item_id = UUID(created["work_item"]["id"])
    assert created["work_item"]["state"] == "queued"

    results = await asyncio.gather(
        *[
            worker_call(
                database,
                settings,
                delegation_id,
                tool="work_item",
                phase="step",
                call_id=f"race-{delegation_id}",
                arguments={"action": "claim", "work_item_id": str(work_item_id)},
            )
            for delegation_id in (fixture.worker_id, second_id)
        ]
    )
    winners = [item for item in results if item.get("ok") is True]
    assert len(winners) == 1, results
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        assert item is not None and item.claim_version == 1
        assert item.claimed_by_delegation_id is not None


async def test_definite_start_failure_is_requeued_and_uncertain_is_not(
    database, settings, monkeypatch
):
    """F：明确启动失败可重新安排；提交结果不明不得自动重发。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    await sleep_main(database, fixture)
    created = await _create_t2(database, settings, fixture, call_id="t2-start")
    work_item_id = UUID(created["work_item"]["id"])

    async def unavailable(_self, request_id, payload):
        raise WorkerUnavailable("worker not reachable")

    monkeypatch.setattr(A2AWorkerClient, "submit", unavailable)
    await start_ready_work_items(database, attempt_settings(settings))
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        assert item is not None
        assert item.state == "queued" and item.attempt_count == 1
        attempts = list(
            (
                await db.scalars(
                    select(AgentDelegationRow).where(
                        AgentDelegationRow.work_item_id == work_item_id
                    )
                )
            ).all()
        )
        assert [row.state for row in attempts] == ["failed"]
        assert attempts[0].diagnostic == "work_item_start_failed:WorkerUnavailable"

    from agent_workbench.execution.a2a_worker import WorkerSubmissionUnknown

    async def unknown(_self, request_id, payload):
        # 请求已发出但没有拿到接单回执：结果未知，不得再创建第二个实例。
        raise WorkerSubmissionUnknown("response lost after send")

    async def lookup_missing(_self, request_id):
        return None

    monkeypatch.setattr(A2AWorkerClient, "submit", unknown)
    monkeypatch.setattr(A2AWorkerClient, "lookup", lookup_missing)
    await start_ready_work_items(database, attempt_settings(settings))
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        assert item is not None
        attempts = list(
            (
                await db.scalars(
                    select(AgentDelegationRow).where(
                        AgentDelegationRow.work_item_id == work_item_id
                    )
                )
            ).all()
        )
        assert len(attempts) == 2, "未知提交不得创建额外执行实例"
        assert item.state == "unknown", (
            item.state,
            item.attempt_count,
            [(row.state, row.diagnostic) for row in attempts],
        )
    assert await start_ready_work_items(database, attempt_settings(settings)) == []


async def test_plain_completion_does_not_wake_main_but_escalation_does(
    database, settings, monkeypatch
):
    """H：普通进度不唤醒 Main；足以影响全局的结果才可靠唤醒。"""
    fixture = await make_mission(database)
    await sleep_main(database, fixture)
    async with database.transaction() as db:
        # 清掉自然结束产生的 no_work，隔离本用例关心的唤醒来源。
        await db.execute(
            update(MissionEventRow)
            .where(MissionEventRow.mission_id == fixture.mission_id)
            .values(delivered_at=datetime.now(UTC))
        )
    records = patch_transport(database, monkeypatch)
    quiet = await _create_t2(database, settings, fixture, call_id="quiet", objective="普通局部工作")
    loud = await _create_t2(
        database,
        settings,
        fixture,
        call_id="loud",
        objective="影响全局方向的结果",
        notify_main_on_completion=True,
    )

    async def submit(_self, request_id, payload):
        async with database.session() as db:
            row = await db.get(AgentDelegationRow, request_id)
            assert row is not None
            context_id = row.context_id
        records[request_id] = {
            "phase": "running",
            "task_id": f"task-{request_id}",
            "worker_id": str(WORKER_ID),
            "task": {"contextId": str(context_id)},
        }
        return make_task(request_id, context_id=context_id)

    monkeypatch.setattr(A2AWorkerClient, "submit", submit)
    await start_ready_work_items(database, settings)
    async with database.session() as db:
        attempts = list(
            (
                await db.scalars(
                    select(AgentDelegationRow).where(
                        AgentDelegationRow.work_item_id.in_(
                            [UUID(quiet["work_item"]["id"]), UUID(loud["work_item"]["id"])]
                        )
                    )
                )
            ).all()
        )
        assert len(attempts) == 2, attempts
        contexts = {attempt.id: attempt.context_id for attempt in attempts}
    for attempt in attempts:
        await DelegationManager(
            database, settings, fixture.session_id, attempt.parent_run_id
        ).project_attempt(
            attempt.id,
            make_task(
                attempt.id,
                context_id=contexts[attempt.id],
                state=TaskState.TASK_STATE_COMPLETED,
                result=worker_result(attempt.id, contexts[attempt.id]),
            ),
        )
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
    awakened = await dispatch_due_missions(database)
    assert len(awakened) == 1


async def test_operation_budget_is_atomic(database, settings, monkeypatch, tmp_path):
    """G：操作额度在同一行锁下扣减；超额在产生副作用前拒绝。"""
    fixture = await make_mission(database)
    records = patch_transport(database, monkeypatch)
    await sleep_main(database, fixture)
    created = await _create_t2(
        database, settings, fixture, call_id="budget", max_operations=1
    )
    work_item_id = UUID(created["work_item"]["id"])
    exec_settings = settings.model_copy(update={"ultra_worker_execution_enabled": True})
    attempt_id = await reserve_attempt(database, exec_settings, work_item_id)
    assert attempt_id is not None
    async with database.transaction() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert attempt is not None
        attempt.a2a_task_id = f"task-{attempt_id}"
        attempt.worker_id = str(WORKER_ID)
    await register(database, records, attempt_id)
    fake = PiFakeExecutor(tmp_path)
    begin = await worker_call(
        database,
        settings,
        attempt_id,
        tool="write",
        phase="begin",
        call_id="budget-write",
        arguments={"path": "note.txt", "content": "alpha"},
        executor=fake,
        service_settings={"ultra_worker_execution_enabled": True},
    )
    assert begin["workspace"]
    first = await worker_call(
        database,
        settings,
        attempt_id,
        tool="write",
        phase="step",
        call_id="budget-write",
        step=1,
        arguments={"action": "write", "path": "note.txt", "content": "alpha"},
        executor=fake,
        service_settings={"ultra_worker_execution_enabled": True},
    )
    assert first["data"]["version"]
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        assert item is not None and item.operations_used == 1
    with pytest.raises(ApiError, match="额度"):
        await worker_call(
            database,
            settings,
            attempt_id,
            tool="write",
            phase="step",
            call_id="budget-write",
            step=2,
            arguments={"action": "write", "path": "note.txt", "content": "beta"},
            executor=fake,
            service_settings={"ultra_worker_execution_enabled": True},
        )
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        assert item is not None and item.operations_used == 1


async def test_claim_release_moves_responsibility_without_touching_evidence(
    database, settings, monkeypatch
):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    second_id: UUID
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        run = await db.get(RunRow, fixture.first_run_id)
        assert mission is not None and run is not None
        second = _delegation(mission, run, fixture.session_id, "Worker B")
        db.add(second)
        await db.flush()
        second_id = second.id
    await sleep_main(database, fixture)
    created = await _create_t2(database, settings, fixture, call_id="handover", claim=False)
    work_item_id = UUID(created["work_item"]["id"])
    claimed = await worker_call(
        database,
        settings,
        second_id,
        tool="work_item",
        phase="step",
        call_id="handover-claim",
        arguments={"action": "claim", "work_item_id": str(work_item_id)},
    )
    assert claimed["ok"] is True
    released = await worker_call(
        database,
        settings,
        second_id,
        tool="work_item",
        phase="step",
        call_id="handover-release",
        arguments={"action": "release", "work_item_id": str(work_item_id)},
    )
    assert released["ok"] is True and released["work_item"]["state"] == "queued"
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        assert item is not None
        assert item.claimed_by_delegation_id is None
        assert item.origin_delegation_id == fixture.worker_id


@pytest.mark.real_executor
@pytest.mark.skipif(
    __import__("os").environ.get("KALI_DOCKER_ACCEPTANCE") != "true",
    reason="Requires the dedicated Docker Executor",
)
async def test_work_item_attempt_executes_real_executor_operation(
    database, settings, monkeypatch
):
    """D：Main 休眠期间，T2 通过真实 Executor 执行工具动作并留下独立证据。

    这里不使用 Mock Executor：命令在 Kali 容器里真实执行，回执与原始输出
    分别来自执行台账与 Artifact CAS。A2A 投递由确定性替身驱动（没有 Pi 模型调用），
    因此本用例证明执行链路，不证明模型自主效果。
    """
    from agent_workbench.domain.worker_tools import open_executor

    assert settings.executor_host == "127.0.0.1", "需要本地 Docker Kali 执行端"
    exec_settings = settings.model_copy(update={"ultra_worker_execution_enabled": True})
    marker = "WORK_ITEM_REAL_EXECUTION_OK"
    fixture = await make_mission(database)
    records = patch_transport(database, monkeypatch)
    async with database.transaction() as db:
        artifact = await _artifact(db, settings, fixture.session_id, b"T1 raw bytes", "t1-evidence")
    await sleep_main(database, fixture)
    created = await _create_t2(
        database,
        settings,
        fixture,
        call_id="real-t2",
        evidence_refs=[str(artifact)],
        objective="在现有授权内核对 T1 证据的真实内容",
    )
    work_item_id = UUID(created["work_item"]["id"])

    attempt_id = await reserve_attempt(database, exec_settings, work_item_id)
    assert attempt_id is not None
    async with database.transaction() as db:
        row = await db.get(AgentDelegationRow, attempt_id)
        assert row is not None
        row.a2a_task_id = f"task-{attempt_id}"
        row.worker_id = str(WORKER_ID)
    await register(database, records, attempt_id)

    async with open_executor(exec_settings) as client:
        begin = await worker_call(
            database,
            exec_settings,
            attempt_id,
            tool="bash",
            phase="begin",
            call_id="real-bash",
            arguments={"command": f"printf {marker}"},
            executor=client,
        )
        assert begin["workspace"].endswith(str(attempt_id))
        step = await worker_call(
            database,
            exec_settings,
            attempt_id,
            tool="bash",
            phase="step",
            call_id="real-bash",
            step=1,
            arguments={"action": "bash", "command": f"printf {marker}"},
            executor=client,
        )
        operation_id = step["operation_id"]
        for _ in range(40):
            if not step.get("pending"):
                break
            await asyncio.sleep(0.25)
            step = await worker_call(
                database,
                exec_settings,
                attempt_id,
                tool="bash",
                phase="poll",
                call_id="real-bash",
                arguments={"operation_id": operation_id},
                executor=client,
            )
    assert not step.get("pending") and not step.get("uncertain"), step
    assert marker in step["data"]["output"]
    refs = step["output_refs"]
    assert refs and refs[0]["artifact_id"]

    async with database.session() as db:
        from agent_workbench.persistence.tables import ArtifactRow, ToolOperationRow

        operation = await db.get(ToolOperationRow, UUID(operation_id))
        saved = await db.get(ArtifactRow, UUID(refs[0]["artifact_id"]))
        item = await db.get(WorkItemRow, work_item_id)
        t1_operation_count = await db.scalar(
            select(func.count())
            .select_from(ToolOperationRow)
            .where(
                ToolOperationRow.run_id == fixture.first_run_id,
                ToolOperationRow.execution_context["agent_delegation_id"].astext
                == str(fixture.worker_id),
            )
        )
        assert operation is not None and saved is not None and item is not None
        assert operation.status == "succeeded" and operation.job_id is not None
        assert operation.execution_context["agent_delegation_id"] == str(attempt_id)
        assert saved.source_operation_id == operation.operation_id
        assert saved.session_id == fixture.session_id
        assert item.operations_used == 1
        assert t1_operation_count == 0, "T2 的工具操作不得记在 T1 名下"
    assert ArtifactStore(settings).read_bytes(saved.relative_key) == marker.encode()


async def test_validated_t1_history_can_seed_t2_without_reusing_instance(
    database, settings, monkeypatch
):
    """方式一：已完成 T1 的历史消息可作为 T2 的初始上下文，但仍是新实例。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    await sleep_main(database, fixture)
    # 先由仍在执行的 T1 提出 T2；续用资格在启动尝试时按当时状态判定。
    reusable = await _create_t2(
        database, settings, fixture, call_id="reuse-yes", reuse_source_context=True
    )
    fresh = await _create_t2(
        database, settings, fixture, call_id="reuse-no", reuse_source_context=True
    )
    async with database.transaction() as db:
        t1 = await db.get(AgentDelegationRow, fixture.worker_id)
        assert t1 is not None
        t1.state = "completed"
        t1_context = t1.context_id

    attempt_id = await reserve_attempt(database, settings, UUID(reusable["work_item"]["id"]))
    assert attempt_id is not None
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert attempt is not None
        assert attempt.handoff_snapshot["resume_from_delegation_id"] == str(fixture.worker_id)
        assert attempt.context_id != t1_context, "复用历史消息不等于复用同一个实例或上下文"
        grant = attempt.authorization_snapshot["work_item_grant"]
        assert grant["context_reuse"] == "messages_only"
        assert grant["context_resume_from"] == str(fixture.worker_id)
    # 未完成的提出者历史不满足续用条件：新尝试按空上下文启动。
    async with database.transaction() as db:
        t1 = await db.get(AgentDelegationRow, fixture.worker_id)
        assert t1 is not None
        t1.state = "working"
    fresh_attempt_id = await reserve_attempt(database, settings, UUID(fresh["work_item"]["id"]))
    assert fresh_attempt_id is not None
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, fresh_attempt_id)
        assert attempt is not None
        assert attempt.handoff_snapshot.get("resume_from_delegation_id") is None
        assert attempt.authorization_snapshot["work_item_grant"]["context_reuse"] is None


async def test_reserved_but_unsubmitted_attempt_is_retried_after_restart(
    database, settings, monkeypatch
):
    """恢复：已占用但从未提交的尝试没有外部副作用，重启后补提交而不是新建第二个。"""
    fixture = await make_mission(database)
    records = patch_transport(database, monkeypatch)
    await sleep_main(database, fixture)
    created = await _create_t2(database, settings, fixture, call_id="crash-window")
    work_item_id = UUID(created["work_item"]["id"])
    attempt_id = await reserve_attempt(database, settings, work_item_id)
    assert attempt_id is not None
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert attempt is not None and attempt.state == "intent"

    submitted: list[UUID] = []

    async def submit(_self, request_id, payload):
        submitted.append(request_id)
        async with database.session() as db:
            row = await db.get(AgentDelegationRow, request_id)
            assert row is not None
            context_id = row.context_id
        records[request_id] = {
            "phase": "running",
            "task_id": f"task-{request_id}",
            "worker_id": str(WORKER_ID),
            "task": {"contextId": str(context_id)},
        }
        return make_task(request_id, context_id=context_id)

    monkeypatch.setattr(A2AWorkerClient, "submit", submit)
    started = await start_ready_work_items(database, attempt_settings(settings))
    assert started == [attempt_id] and submitted == [attempt_id]
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        attempts = list(
            (
                await db.scalars(
                    select(AgentDelegationRow).where(
                        AgentDelegationRow.work_item_id == work_item_id
                    )
                )
            ).all()
        )
        assert item is not None and item.attempt_count == 1
        assert len(attempts) == 1 and attempts[0].id == attempt_id


async def test_invalid_worker_artifact_is_not_a_trusted_completion(
    database, settings, monkeypatch
):
    """远端 completed，但结果 Artifact 校验失败：保留执行事实，不冒充可信完成。"""
    fixture = await make_mission(database)
    records = patch_transport(database, monkeypatch)
    await sleep_main(database, fixture)
    created = await _create_t2(database, settings, fixture, call_id="invalid-result")
    work_item_id = UUID(created["work_item"]["id"])

    async def submit(_self, request_id, payload):
        async with database.session() as db:
            row = await db.get(AgentDelegationRow, request_id)
            assert row is not None
            context_id = row.context_id
        records[request_id] = {
            "phase": "running",
            "task_id": f"task-{request_id}",
            "worker_id": str(WORKER_ID),
            "task": {"contextId": str(context_id)},
        }
        return make_task(request_id, context_id=context_id)

    monkeypatch.setattr(A2AWorkerClient, "submit", submit)
    started = await start_ready_work_items(database, attempt_settings(settings))
    assert len(started) == 1
    attempt_id = started[0]
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert attempt is not None
        context_id = attempt.context_id
    # 结果声明的 context 与尝试不一致 → 控制端拒绝采信该结果。
    forged = worker_result(attempt_id, uuid4(), summary="伪造上下文的结果")
    projected = await DelegationManager(
        database, settings, fixture.session_id, (await _attempt_parent(database, attempt_id))
    ).project_attempt(
        attempt_id,
        make_task(
            attempt_id,
            context_id=context_id,
            state=TaskState.TASK_STATE_COMPLETED,
            result=forged,
        ),
    )
    assert projected.state == "completed" and projected.result_artifact_id is None
    assert (projected.diagnostic or "").startswith("invalid_worker_artifact")
    async with database.session() as db:
        item = await db.get(WorkItemRow, work_item_id)
        assert item is not None
    assert item.state == "completed", "远端执行确实结束了"
    assert item.result_trust == "invalid", "结果不可采信必须显式表达"
    assert item.result_artifact_id is None
    assert (item.result_summary or "").strip(), "必须说明结果为何不可用"


async def test_mission_shared_operation_budget_cannot_be_multiplied_by_new_items(
    database, settings, monkeypatch
):
    """共享额度来自 Mission；连续创建 T2/T3/T4 只能从同一池子划拨。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    await sleep_main(database, fixture)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        mission.operations_budget = 5
        mission.operations_allocated = 0
    grants = []
    for index in range(3):
        created = await _create_t2(
            database,
            settings,
            fixture,
            call_id=f"budget-{index}",
            objective=f"预算任务 {index}",
            max_operations=4,
        )
        assert created["ok"] is True
        grants.append(
            (
                created["work_item"]["max_operations"],
                created["work_item"]["budget_state"],
            )
        )
    assert grants == [(4, "allocated"), (1, "allocated"), (0, "exhausted")], grants
    async with database.session() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        assert mission.operations_allocated == 5
    # 额度耗尽的任务可以登记，但运行时不会启动它，也不会凭空扩大额度。
    async with database.session() as db:
        exhausted = await db.scalar(
            select(WorkItemRow).where(
                WorkItemRow.mission_id == fixture.mission_id,
                WorkItemRow.budget_state == "exhausted",
            )
        )
        assert exhausted is not None and exhausted.max_operations == 0


async def test_main_can_query_work_item_source_and_result(database, settings):
    """Main 与 Worker 对等：能按 Work Item ID 读取来源、尝试、结果与证据。"""
    fixture = await make_mission(database)
    async with database.transaction() as db:
        artifact = await _artifact(db, settings, fixture.session_id, b"source bytes", "main-query")
        created, _ = await work_items.create(
            db,
            mission_id=fixture.mission_id,
            origin_delegation_id=fixture.worker_id,
            objective="Main 需要能查到的任务",
            background="来源说明",
            evidence_refs=[artifact],
            idempotency_key="main-query-item",
            max_operations=8,
        )
    box = toolbox(
        database,
        settings,
        SimpleNamespace(session_id=fixture.session_id, run_id=fixture.first_run_id),
    )
    from agent_workbench.agent.context import RunContext
    from agent_workbench.tools.work_items import get_work_item, list_work_items

    runtime = SimpleNamespace(context=RunContext(toolbox=box))
    overview = json.loads(await cast(Any, list_work_items).coroutine(runtime, None, 20))
    assert overview["mission"]["id"] == str(fixture.mission_id)
    assert any(row["id"] == str(created.id) for row in overview["work_items"])
    detail = json.loads(await cast(Any, get_work_item).coroutine(runtime, str(created.id)))
    assert detail["objective"] == "Main 需要能查到的任务"
    assert detail["origin_delegation_id"] == str(fixture.worker_id)
    assert detail["evidence_refs"] == [str(artifact)]
    assert detail["attempts"] == []
    assert detail["result_artifact"] is None


async def test_ready_selection_rotates_across_missions(database, settings, monkeypatch):
    """候选按 Mission 轮转：单一 Mission 不能长期占据调度前缀。"""
    first = await make_mission(database)
    second = await make_mission(database)
    patch_transport(database, monkeypatch)
    await sleep_main(database, first)
    await sleep_main(database, second)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, first.mission_id)
        assert mission is not None
        for index in range(3):
            await work_items.create(
                db,
                mission_id=mission.id,
                origin_delegation_id=first.worker_id,
                objective=f"first-{index}",
                idempotency_key=f"first-{index}",
                max_operations=4,
            )
        other = await db.get(MissionRow, second.mission_id)
        assert other is not None
        await work_items.create(
            db,
            mission_id=other.id,
            origin_delegation_id=second.worker_id,
            objective="second-only",
            idempotency_key="second-only",
            max_operations=4,
        )
    async with database.session() as db:
        ready = await work_items.ready_for_attempt(db, limit=2)
        rows = list(
            (
                await db.scalars(select(WorkItemRow).where(WorkItemRow.id.in_(ready)))
            ).all()
        )
    missions = {row.mission_id for row in rows}
    assert missions == {first.mission_id, second.mission_id}, "必须跨 Mission 轮转"
