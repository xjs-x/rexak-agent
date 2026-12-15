"""同一活跃 Worker 在多个 Work Item 间连续执行的最小闭环。

真实 PostgreSQL + 真实 Worker 工具通道签名；Executor 用既有测试替身，
真实 Docker 链路由 `test_work_item_live_loop.py` 覆盖。
"""

from __future__ import annotations

from uuid import UUID

import pytest
from sqlalchemy import func, select

from agent_workbench.contracts.errors import ApiError
from agent_workbench.domain.missions import decide
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    MissionRow,
    RunRow,
    ToolOperationRow,
    WorkItemRow,
)
from tests.integration.test_work_items import (
    _create_t2,
    make_mission,
    make_task,
    patch_transport,
    worker_call,
)
from tests.support.pi_executor import PiFakeExecutor

pytestmark = pytest.mark.integration


async def _ops_for(database, delegation_id: UUID) -> list[ToolOperationRow]:
    async with database.session() as db:
        return list(
            (
                await db.scalars(
                    select(ToolOperationRow).where(
                        ToolOperationRow.execution_context["agent_delegation_id"].astext
                        == str(delegation_id)
                    )
                )
            ).all()
        )


async def test_active_worker_switches_between_work_items_without_losing_identity(
    database, settings, monkeypatch, tmp_path
):
    """#8：同一活跃上下文顺序执行 T2/T3，操作归属不串台，也不新建 A2A 实例。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    fake = PiFakeExecutor(tmp_path)
    service_settings = {"ultra_worker_execution_enabled": True}
    first = await _create_t2(database, settings, fixture, call_id="inline-t2", objective="T2 内联", start_inline=True)
    second = await _create_t2(database, settings, fixture, call_id="inline-t3", objective="T3 内联")
    first_id = UUID(first["work_item"]["id"])
    second_id = UUID(second["work_item"]["id"])

    async def no_new_task(_self, request_id, payload):
        raise AssertionError("活跃上下文切换不应创建新的 A2A 任务")

    monkeypatch.setattr("agent_workbench.execution.a2a_worker.A2AWorkerClient.submit", no_new_task)

    activated = first
    assert activated["ok"] is True
    attempt_id = UUID(activated["attempt_id"])
    assert activated["remaining_operations"] > 0
    async with database.session() as db:
        main = await db.get(AgentDelegationRow, fixture.worker_id)
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert main is not None and attempt is not None
        assert attempt.context_id == main.context_id, "同一个活跃上下文"
        assert attempt.a2a_task_id is None, "内联尝试没有独立的 A2A 任务"
        assert attempt.authorization_snapshot["worker_task_id"] == main.a2a_task_id
        assert attempt.authorization_snapshot["inline_attempt"] is True
        assert attempt.work_item_id == first_id
        main_context = main.context_id

    # 对内联尝试做 A2A 对账不得把它误判为 unknown。
    from agent_workbench.domain.agent_delegations import DelegationManager

    refreshed = await DelegationManager(
        database, settings, fixture.session_id, fixture.first_run_id
    ).refresh(attempt_id)
    assert refreshed.state == "working"
    begin = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="write",
        phase="begin",
        call_id="inline-write",
        arguments={"path": "t2.txt", "content": "t2"},
        work_item_id=first_id,
        executor=fake,
        service_settings=service_settings,
    )
    assert begin["workspace"]
    step = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="write",
        phase="step",
        call_id="inline-write",
        step=1,
        arguments={"action": "write", "path": "t2.txt", "content": "t2"},
        work_item_id=first_id,
        executor=fake,
        service_settings=service_settings,
    )
    assert step["data"]["version"]
    await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="write",
        phase="finish",
        call_id="inline-write",
        arguments={},
        executor=fake,
        service_settings=service_settings,
        work_item_id=first_id,
        result={"content": [{"type": "text", "text": "written"}]},
    )
    operations = await _ops_for(database, attempt_id)
    # 一个工具调用包含"聚合意图 + 真实叶子操作"两条台账记录，二者都归属该尝试。
    assert len(operations) == 2
    assert {
        (op.execution_context or {}).get("work_item_id") for op in operations
    } == {str(first_id)}
    main_ops = await _ops_for(database, fixture.worker_id)
    attempt_ops = await _ops_for(database, attempt_id)
    assert not main_ops, {
        "main": str(fixture.worker_id),
        "attempt": str(attempt_id),
        "main_ops": [
            {k: (op.execution_context or {}).get(k) for k in ("agent_delegation_id", "work_item_id")}
            for op in main_ops
        ],
        "attempt_ops": [op.tool_name for op in attempt_ops],
    }

    from agent_workbench.contracts.collaboration import WorkerFindingRequest
    from agent_workbench.domain.collaboration import CollaborationService, collaboration_signature
    from agent_workbench.persistence.tables import DelegationCollaborationRow
    from tests.integration.test_ultra_delegations import TOKEN

    refs = [ref for op in attempt_ops for ref in (op.result_snapshot or {}).get("output_refs", [])]
    assert refs, "内联输出必须有真实工件回执"
    value = WorkerFindingRequest(task_id=main.a2a_task_id, worker_id=main.worker_id,
        context_id=main.context_id, tool_call_id="inline-finding", work_item_id=first_id,
        summary="T2 阶段结果", output_refs=refs[:1])
    cfg = settings.model_copy(update={"ultra_worker_token": TOKEN})
    service = CollaborationService(database, cfg)
    receipt = await service.report(main.id, value, collaboration_signature(TOKEN, main.id, value))
    async with database.session() as db:
        finding = await db.get(DelegationCollaborationRow, UUID(receipt["event_id"]))
        assert finding.payload["execution_delegation_id"] == str(attempt_id)
        assert finding.payload["work_item_id"] == str(first_id)
        assert finding.payload["verification"] == "unverified_candidate"
        from agent_workbench.domain.worker_progress import worker_progress
        progress = await worker_progress(db, main)
        assert progress["reported_findings"][0]["work_item_id"] == str(first_id)
        assert progress["reported_findings"][0]["delivered_at"] is None
        assert progress["active_inline_work"]["attempt_id"] == str(attempt_id)
        assert progress["delivery"]["objective_satisfaction"] == "unknown"
    for index in range(1, 10):
        additional = value.model_copy(update={"tool_call_id": f"finding-page-{index}"})
        await service.report(main.id, additional, collaboration_signature(TOKEN, main.id, additional))
    async with database.session() as db:
        first_page = await worker_progress(db, main)
        assert len(first_page["reported_findings"]) == 8
        assert first_page["findings_page"]["has_more"]
        tail = await worker_progress(db, main, findings_after=first_page["findings_page"]["next_after"])
        assert len(tail["reported_findings"]) == 2
        assert not tail["findings_page"]["has_more"]
        assert not ({item["event_id"] for item in first_page["reported_findings"]}
                    & {item["event_id"] for item in tail["reported_findings"]})
    wrong = value.model_copy(update={"work_item_id": None, "tool_call_id": "wrong-host"})
    with pytest.raises(ApiError):
        await service.report(main.id, wrong, collaboration_signature(TOKEN, main.id, wrong))

    finished = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id="finish-t2",
        arguments={
            "action": "finish",
            "work_item_id": str(first_id),
            "summary": "T2 已在同一上下文中完成",
        },
    )
    assert finished["ok"] is True and finished["result_artifact_id"]
    async with database.session() as db:
        item = await db.get(WorkItemRow, first_id)
        main = await db.get(AgentDelegationRow, fixture.worker_id)
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert item is not None and main is not None and attempt is not None
        assert item.state == "completed" and item.result_trust == "verified"
        assert attempt.state == "completed"
        assert main.state == "working", "主任务不受影响"
        assert item.claimed_by_delegation_id == attempt.id

    # 继续执行第二个任务：新尝试、同一上下文、操作互不混淆。
    activated2 = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id="activate-t3",
        arguments={"action": "activate", "work_item_id": str(second_id)},
    )
    assert activated2["ok"] is True
    attempt2 = UUID(activated2["attempt_id"])
    assert attempt2 != attempt_id
    async with database.session() as db:
        second_attempt = await db.get(AgentDelegationRow, attempt2)
        assert second_attempt is not None and second_attempt.context_id == main_context
    await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="bash",
        phase="begin",
        call_id="inline-bash",
        arguments={"command": "printf t3"},
        work_item_id=second_id,
        executor=fake,
        service_settings=service_settings,
    )
    await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="bash",
        phase="step",
        call_id="inline-bash",
        step=1,
        arguments={"action": "bash", "command": "printf t3"},
        work_item_id=second_id,
        executor=fake,
        service_settings=service_settings,
    )
    await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id="finish-t3",
        arguments={
            "action": "finish",
            "work_item_id": str(second_id),
            "summary": "T3 完成",
        },
    )
    assert len(await _ops_for(database, attempt2)) == 2
    assert len(await _ops_for(database, attempt_id)) == 2
    async with database.session() as db:
        first_ops = await db.scalar(
            select(func.count())
            .select_from(ToolOperationRow)
            .where(
                ToolOperationRow.execution_context["work_item_id"].astext == str(first_id)
            )
        )
        second_ops = await db.scalar(
            select(func.count())
            .select_from(ToolOperationRow)
            .where(
                ToolOperationRow.execution_context["work_item_id"].astext == str(second_id)
            )
        )
        assert first_ops == 2 and second_ops == 2


async def test_inline_execution_stops_when_mission_closes(database, settings, monkeypatch, tmp_path):
    """#11：Mission 暂停后，活跃实例不能继续使用失效授权。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    fake = PiFakeExecutor(tmp_path)
    created = await _create_t2(database, settings, fixture, call_id="stale", objective="暂停后不得执行", start_inline=True)
    work_item_id = UUID(created["work_item"]["id"])
    activated = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id="activate-stale",
        arguments={"action": "activate", "work_item_id": str(work_item_id)},
    )
    assert activated["ok"] is True
    async with database.transaction() as db:
        run = await db.get(RunRow, fixture.first_run_id)
        assert run is not None
        run.status = "running"
        await decide(
            db, run=run, action="sleep", reason="让出资源", decision_ref="stale-sleep"
        )
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission is not None
        mission.status = "paused"
        mission.execution_control_version += 1
    with pytest.raises(ApiError, match=r"委派已停止|Mission"):
        await worker_call(
            database,
            settings,
            fixture.worker_id,
            tool="write",
            phase="begin",
            call_id="stale-write",
            arguments={"path": "x.txt", "content": "x"},
            work_item_id=work_item_id,
            executor=fake,
            service_settings={"ultra_worker_execution_enabled": True},
        )
    with pytest.raises(ApiError, match=r"委派已停止|Mission"):
        await worker_call(
            database,
            settings,
            fixture.worker_id,
            tool="work_item",
            phase="step",
            call_id="stale-activate",
            arguments={"action": "activate", "work_item_id": str(work_item_id)},
        )


async def test_normal_parent_working_refresh_never_settles_active_inline_attempt(
    database, settings, monkeypatch, tmp_path
):
    """父任务仍在 working 时，普通刷新（工具调用前后）不得结算活跃 T2。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    fake = PiFakeExecutor(tmp_path)
    service_settings = {"ultra_worker_execution_enabled": True}
    created = await _create_t2(
        database, settings, fixture, call_id="refresh-t2", objective="T2 刷新边界"
    )
    work_item_id = UUID(created["work_item"]["id"])
    activated = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id="refresh-activate",
        arguments={"action": "activate", "work_item_id": str(work_item_id)},
    )
    attempt_id = UUID(activated["attempt_id"])
    from agent_workbench.domain.agent_delegations import DelegationManager

    manager = DelegationManager(
        database, settings, fixture.session_id, fixture.first_run_id
    )

    async def parent_working_refresh() -> None:
        async with database.transaction() as db:
            main = await db.get(AgentDelegationRow, fixture.worker_id)
            assert main is not None and main.a2a_task_id is not None
        task = make_task(fixture.worker_id, context_id=main.context_id)
        task.id = main.a2a_task_id
        projected = await manager._project(fixture.worker_id, task)
        assert projected.state == "working"
        async with database.session() as db:
            attempt = await db.get(AgentDelegationRow, attempt_id)
            item = await db.get(WorkItemRow, work_item_id)
            assert attempt is not None and item is not None
            assert attempt.state == "working", "活跃 T2 不得因父任务普通刷新被结算"
            assert attempt.authorization_snapshot.get("inline_active", True) is True
            assert item.state == "running"
            assert item.claimed_by_delegation_id == attempt.id

    # 在 T2 首次工具调用之前刷新。
    await parent_working_refresh()
    begin = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="write",
        phase="begin",
        call_id="refresh-write",
        arguments={"path": "before-after.txt", "content": "x"},
        work_item_id=work_item_id,
        executor=fake,
        service_settings=service_settings,
    )
    assert begin["workspace"]
    await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="write",
        phase="step",
        call_id="refresh-write",
        step=1,
        arguments={"action": "write", "path": "before-after.txt", "content": "x"},
        work_item_id=work_item_id,
        executor=fake,
        service_settings=service_settings,
    )
    await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="write",
        phase="finish",
        call_id="refresh-write",
        arguments={},
        work_item_id=work_item_id,
        executor=fake,
        service_settings=service_settings,
        result={"content": [{"type": "text", "text": "written"}]},
    )
    # T2 已有真实 Operation 后再次刷新。
    await parent_working_refresh()
    finished = await worker_call(
        database,
        settings,
        fixture.worker_id,
        tool="work_item",
        phase="step",
        call_id="refresh-finish",
        arguments={
            "action": "finish",
            "work_item_id": str(work_item_id),
            "summary": "刷新后仍可正常完成",
        },
    )
    assert finished["ok"] is True
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        item = await db.get(WorkItemRow, work_item_id)
        assert attempt is not None and item is not None
        assert attempt.state == "completed"
        assert item.state == "completed" and item.result_trust == "verified"


async def test_activate_deactivate_and_finish_are_stable_under_retries(
    database, settings, monkeypatch
):
    """重复 activate / deactivate 后再进入 / 重复 finish 都复用同一 Attempt。"""
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    first = await _create_t2(
        database, settings, fixture, call_id="idem-t2", objective="T2 幂等"
    )
    second = await _create_t2(
        database, settings, fixture, call_id="idem-t3", objective="T3 幂等"
    )
    t2, t3 = UUID(first["work_item"]["id"]), UUID(second["work_item"]["id"])

    async def work(action: str, item: UUID, call_id: str) -> dict:
        return await worker_call(
            database,
            settings,
            fixture.worker_id,
            tool="work_item",
            phase="step",
            call_id=call_id,
            arguments={"action": action, "work_item_id": str(item)},
        )

    a1 = await work("activate", t2, "idem-activate-1")
    a2 = await work("activate", t2, "idem-activate-2")
    assert a1["attempt_id"] == a2["attempt_id"] and a2["reused"] is True
    attempt_id = UUID(a1["attempt_id"])

    deactivated = await work("deactivate", t2, "idem-deactivate")
    assert deactivated["deactivated_work_item_id"] == str(t2)
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert attempt is not None
        assert attempt.state == "working", "deactivate 不等于完成或取消 T2"
        assert attempt.authorization_snapshot["inline_active"] is False

    # 退出绑定后可以进入另一个 Work Item，且服务端只保留一个活跃归属。
    a3 = await work("activate", t3, "idem-activate-t3")
    assert a3["ok"] is True and UUID(a3["attempt_id"]) != attempt_id
    conflict = await work("activate", t2, "idem-conflict")
    assert conflict["ok"] is False and conflict["error"] == "conflict"

    # 从 T3 退出后重新进入 T2，必须恢复原 Attempt，而不是新建。
    await work("deactivate", t3, "idem-deactivate-t3")
    a4 = await work("activate", t2, "idem-reactivate-t2")
    assert a4["attempt_id"] == str(attempt_id) and a4["reused"] is True
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert attempt is not None and attempt.authorization_snapshot["inline_active"] is True

    # 模拟工具回执丢失后的重试：同一 finish 连续调用两次。
    finish_args = {
        "action": "finish",
        "work_item_id": str(t2),
        "summary": "幂等完成",
    }
    f1 = await worker_call(
        database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="idem-finish-1", arguments=finish_args,
    )
    f2 = await worker_call(
        database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="idem-finish-2", arguments=finish_args,
    )
    assert f1["ok"] is True and f2["ok"] is True
    assert f1["result_artifact_id"] == f2["result_artifact_id"]
    async with database.session() as db:
        attempt = await db.get(AgentDelegationRow, attempt_id)
        item = await db.get(WorkItemRow, t2)
        assert attempt is not None and item is not None
        assert attempt.state == "completed"
        assert attempt.authorization_snapshot["inline_active"] is False
        assert item.state == "completed"
        assert (
            await db.scalar(
                select(func.count())
                .select_from(AgentDelegationRow)
                .where(AgentDelegationRow.work_item_id == t2)
            )
        ) == 1, "重复 finish 不得创建第二个 Attempt"
    # 已完成的 Work Item 不会被重新激活。
    completed = await work("activate", t2, "idem-reactivate-completed")
    assert completed["ok"] is False and completed["error"] == "conflict"


async def test_output_refs_are_owned_by_the_actual_execution_identity(
    database, settings, monkeypatch, tmp_path
):
    """T1 与 T2 的输出引用分别通过各自 Delegation 的原始来源校验。"""
    from agent_workbench.contracts.delegation import WorkerOutputRef, WorkerResult
    from agent_workbench.domain.worker_tools import validate_output_refs

    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    fake = PiFakeExecutor(tmp_path)
    service_settings = {"ultra_worker_execution_enabled": True}
    created = await _create_t2(
        database, settings, fixture, call_id="refs-t2", objective="T2 输出归属"
    )
    item_id = UUID(created["work_item"]["id"])
    activated = await worker_call(
        database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="refs-activate", arguments={"action": "activate", "work_item_id": str(item_id)},
    )
    attempt_id = UUID(activated["attempt_id"])

    async def run_tool(delegation_id, item, call_id, tool, args, action) -> None:
        await worker_call(
            database, settings, delegation_id, tool=tool, phase="begin",
            call_id=call_id, arguments=args, work_item_id=item,
            executor=fake, service_settings=service_settings,
        )
        await worker_call(
            database, settings, delegation_id, tool=tool, phase="step", step=1,
            call_id=call_id, arguments=action, work_item_id=item,
            executor=fake, service_settings=service_settings,
        )
        await worker_call(
            database, settings, delegation_id, tool=tool, phase="finish",
            call_id=call_id, arguments={}, work_item_id=item,
            executor=fake, service_settings=service_settings,
            result={"content": [{"type": "text", "text": "done"}]},
        )

    await run_tool(
        fixture.worker_id, item_id, "t2-write", "write",
        {"path": "t2-ref.txt", "content": "t2-owned"},
        {"action": "write", "path": "t2-ref.txt", "content": "t2-owned"},
    )
    await run_tool(
        fixture.worker_id, None, "t1-bash", "bash", {"command": "printf 't1-owned\\n'"},
        {"action": "bash", "command": "printf 't1-owned\\n'"},
    )

    async def refs_for(delegation_id: UUID) -> list[WorkerOutputRef]:
        for operation in await _ops_for(database, delegation_id):
            raw = (operation.result_snapshot or {}).get("output_refs") or []
            if raw:
                return [WorkerOutputRef.model_validate(value) for value in raw]
        raise AssertionError(f"no captured output refs for {delegation_id}")

    async with database.session() as db:
        main = await db.get(AgentDelegationRow, fixture.worker_id)
        attempt = await db.get(AgentDelegationRow, attempt_id)
        assert main is not None and attempt is not None
        t1_refs = await refs_for(main.id)
        t2_refs = await refs_for(attempt.id)

        def as_result(refs: list[WorkerOutputRef], context_id: UUID) -> WorkerResult:
            return WorkerResult(
                task_id="task-output-refs",
                status="completed",
                summary="ownership",
                observations=[],
                evidence_refs=[],
                output_refs=refs,
                unresolved_questions=[],
                suggested_next_steps=[],
                context_id=context_id,
            )

        assert await validate_output_refs(db, settings, main, as_result(t1_refs, main.context_id))
        assert not await validate_output_refs(db, settings, main, as_result(t2_refs, main.context_id))
        assert await validate_output_refs(db, settings, attempt, as_result(t2_refs, attempt.context_id))
        assert not await validate_output_refs(db, settings, attempt, as_result(t1_refs, attempt.context_id))

    # T2 完成后返回 T1；T1 的最终结果仍能通过自身来源校验。
    finished = await worker_call(
        database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="refs-finish", arguments={
            "action": "finish", "work_item_id": str(item_id), "summary": "T2 completed",
        },
    )
    assert finished["ok"] is True
    async with database.session() as db:
        main = await db.get(AgentDelegationRow, fixture.worker_id)
        assert main is not None
        result = WorkerResult(
            task_id="task-t1-final",
            status="completed",
            summary="T1 final",
            observations=[],
            evidence_refs=[],
            output_refs=t1_refs,
            unresolved_questions=[],
            suggested_next_steps=[],
            context_id=main.context_id,
        )
        assert await validate_output_refs(db, settings, main, result)


async def test_parent_cancel_settles_inline_leaf_operations_by_parent_child_relation(
    database, settings, monkeypatch, tmp_path
):
    """父取消必须查到 Attempt ID 记账的叶子操作，并区分已停止与未确认。"""
    from contextlib import asynccontextmanager

    from a2a.types import TaskState

    from agent_workbench.domain.agent_delegations import DelegationManager
    from agent_workbench.execution.a2a_worker import A2AWorkerClient
    from agent_workbench.persistence.tables import ToolOperationRow

    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    fake = PiFakeExecutor(tmp_path)
    fake.hang = True
    service_settings = {"ultra_worker_execution_enabled": True}
    created = await _create_t2(
        database, settings, fixture, call_id="cancel-t2", objective="T2 取消核对"
    )
    item_id = UUID(created["work_item"]["id"])
    activated = await worker_call(
        database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="cancel-activate", arguments={"action": "activate", "work_item_id": str(item_id)},
    )
    attempt_id = UUID(activated["attempt_id"])
    await worker_call(
        database, settings, fixture.worker_id, tool="bash", phase="begin",
        call_id="cancel-bash", arguments={"command": "sleep 30"},
        work_item_id=item_id, executor=fake, service_settings=service_settings,
    )
    started = await worker_call(
        database, settings, fixture.worker_id, tool="bash", phase="step", step=1,
        call_id="cancel-bash", arguments={"action": "bash", "command": "sleep 30"},
        work_item_id=item_id, executor=fake, service_settings=service_settings,
    )
    assert started.get("pending") is True

    @asynccontextmanager
    async def executor(_settings):
        yield fake

    async def remote_cancel(_self, delegation_id, _task_id):
        async with database.session() as db:
            main = await db.get(AgentDelegationRow, delegation_id)
            assert main is not None
        task = make_task(delegation_id, context_id=main.context_id, state=TaskState.TASK_STATE_CANCELED)
        task.id = main.a2a_task_id
        return task

    monkeypatch.setattr("agent_workbench.domain.worker_tools.open_executor", executor)
    monkeypatch.setattr(A2AWorkerClient, "cancel", remote_cancel)
    manager = DelegationManager(database, settings, fixture.session_id, fixture.first_run_id)
    cancelled = await manager.cancel(fixture.worker_id)
    assert cancelled.state == "cancelled"
    async with database.session() as db:
        main = await db.get(AgentDelegationRow, fixture.worker_id)
        attempt = await db.get(AgentDelegationRow, attempt_id)
        item = await db.get(WorkItemRow, item_id)
        leaf = await db.scalar(
            select(ToolOperationRow).where(
                ToolOperationRow.execution_context["agent_delegation_id"].astext == str(attempt_id),
                ToolOperationRow.execution_context["parent_worker_operation"].astext.is_not(None),
            )
        )
        assert main is not None and attempt is not None and item is not None and leaf is not None
        assert main.state == "cancelled"
        assert attempt.state == "cancelled", "叶子操作已确认停止后才可标记 cancelled"
        assert attempt.cancel_requested is True
        assert item.state == "cancelled"
        assert leaf.status == "failed"
        assert fake.resources[
            fake.operations[started["operation_id"]]["resource_id"]
        ].state == "exited"

    # 远端执行状态无法核对时，父与子都保持 cancel_requested，不能写成 cancelled。
    fixture2 = await make_mission(database)
    created2 = await _create_t2(
        database, settings, fixture2, call_id="unknown-t2", objective="T2 未知核对"
    )
    item2 = UUID(created2["work_item"]["id"])
    activated2 = await worker_call(
        database, settings, fixture2.worker_id, tool="work_item", phase="step",
        call_id="unknown-activate", arguments={"action": "activate", "work_item_id": str(item2)},
    )
    attempt2 = UUID(activated2["attempt_id"])

    class LostExecutor(PiFakeExecutor):
        async def execution_operation(self, operation_id):
            return {}

    lost = LostExecutor(tmp_path)
    lost.hang = True
    await worker_call(
        database, settings, fixture2.worker_id, tool="bash", phase="begin",
        call_id="unknown-bash", arguments={"command": "sleep 30"},
        work_item_id=item2, executor=lost, service_settings=service_settings,
    )
    pending2 = await worker_call(
        database, settings, fixture2.worker_id, tool="bash", phase="step", step=1,
        call_id="unknown-bash", arguments={"action": "bash", "command": "sleep 30"},
        work_item_id=item2, executor=lost, service_settings=service_settings,
    )
    assert pending2.get("pending") is True

    @asynccontextmanager
    async def lost_executor(_settings):
        yield lost

    monkeypatch.setattr("agent_workbench.domain.worker_tools.open_executor", lost_executor)
    manager2 = DelegationManager(database, settings, fixture2.session_id, fixture2.first_run_id)
    unresolved = await manager2.cancel(fixture2.worker_id)
    assert unresolved.state == "cancel_requested"
    async with database.session() as db:
        main2 = await db.get(AgentDelegationRow, fixture2.worker_id)
        attempt_row = await db.get(AgentDelegationRow, attempt2)
        item_row = await db.get(WorkItemRow, item2)
        leaf2 = await db.scalar(
            select(ToolOperationRow).where(
                ToolOperationRow.execution_context["agent_delegation_id"].astext == str(attempt2),
                ToolOperationRow.execution_context["parent_worker_operation"].astext.is_not(None),
            )
        )
        assert main2 is not None and attempt_row is not None and item_row is not None and leaf2 is not None
        assert main2.state == "cancel_requested" and main2.diagnostic == "executor_cancel_unconfirmed"
        assert attempt_row.state == "cancel_requested", "本地请求不能冒充远端已停止"
        assert attempt_row.diagnostic == "parent_cancel_unconfirmed"
        assert item_row.state == "running", "未确认前不得把 Work Item 结算成 cancelled/unknown"
        assert leaf2.status == "unknown"
