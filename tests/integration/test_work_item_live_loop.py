"""端到端实活验收：真实 API + 真实 Node/Pi(A2A) + 真实 Kali Executor。

覆盖：Main 委派 T1 并休眠 → Worker T1 真实执行 → Worker 通道自主创建 T2 →
运行时为 T2 启动新的执行实例 → T2 真实执行 → 结果唤醒 Main。

模型侧是确定性替身（脚本 Main / Pi mock），因此本用例证明**执行与调度链路**，
不证明真实模型的自主发现能力。
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import os
import socket
import subprocess
import sys
from typing import Any
from uuid import UUID

import httpx
import pytest
from sqlalchemy import func, select

from agent_workbench.agent import factory
from agent_workbench.config.settings import REPO_ROOT, get_settings
from agent_workbench.contracts.enums import RunStatus
from agent_workbench.domain.agent_delegations import DelegationManager
from agent_workbench.domain.missions import create_for_run, dispatch_due_missions
from agent_workbench.domain.run_state import create_run
from agent_workbench.persistence.repositories import SessionRepository
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    MissionEventRow,
    MissionRow,
    RunRow,
    ToolOperationRow,
    WorkItemRow,
)
from agent_workbench.runtime.runner import AgentRunner
from agent_workbench.runtime.work_items import start_ready_work_items
from tests.integration.test_ultra_delegations import TOKEN, LocalWorker
from tests.integration.test_weakness_closure import SteppedModel, _call
from tests.support.scripted_model import final_text

pytestmark = [
    pytest.mark.integration,
    pytest.mark.real_executor,
    pytest.mark.skipif(
        os.environ.get("KALI_DOCKER_ACCEPTANCE") != "true",
        reason="Requires the dedicated Docker Executor",
    ),
]


def free_port() -> int:
    with socket.socket() as bound:
        bound.bind(("127.0.0.1", 0))
        return int(bound.getsockname()[1])


async def wait_until(predicate, *, timeout: float = 60.0, interval: float = 0.2):  # type: ignore[no-untyped-def]
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        value = await predicate()
        if value:
            return value
        await asyncio.sleep(interval)
    raise AssertionError("等待条件超时")


def worker_signature(delegation_id: UUID, value: dict[str, Any]) -> str:
    identity = (
        f"tools:v1:{delegation_id}:{value['task_id']}:{value['worker_id']}:{value['context_id']}"
    )
    return hmac.new(TOKEN.encode(), identity.encode(), hashlib.sha256).hexdigest()


async def _running(manager: DelegationManager, delegation_id: UUID):
    record = await manager.refresh(delegation_id)
    return record if record.state in {"accepted", "working"} else None


async def _settled(manager: DelegationManager, delegation_id: UUID):
    record = await manager.refresh(delegation_id)
    return record if record.state in {"completed", "failed", "cancelled", "rejected"} else None


async def test_live_worker_creates_and_executes_t2_while_main_sleeps(
    database, settings, monkeypatch, tmp_path
):
    assert settings.executor_host == "127.0.0.1", "需要本地 Docker Kali 执行端"
    live = get_settings()
    live.ultra_worker_execution_enabled = True
    live.ultra_worker_token = TOKEN

    marker_t2 = "WORK_ITEM_INLINE_REAL_OK"
    port = free_port()
    # 先起 Worker（只需知道 API 的未来端口），再起 API（需要 Worker 的 A2A 地址）。
    log_path = tmp_path / "live-worker.log"
    worker = LocalWorker(live, log_path, control_url=f"http://127.0.0.1:{port}")
    worker.start(delay=1)
    live.ultra_worker_url = f"http://127.0.0.1:{worker.port}"
    env = {
        **os.environ,
        "WORKBENCH_ULTRA_WORKER_TOKEN": TOKEN,
        "WORKBENCH_ULTRA_WORKER_EXECUTION_ENABLED": "true",
        "WORKBENCH_ULTRA_WORKER_URL": live.ultra_worker_url,
    }
    api_log = (tmp_path / "live-api.log").open("wb")
    api = subprocess.Popen(
        [sys.executable, "-m", "agent_workbench.cli", "api", "--port", str(port)],
        cwd=REPO_ROOT,
        env=env,
        stdout=api_log,
        stderr=api_log,
    )

    async def ready():  # type: ignore[no-untyped-def]
        if api.poll() is not None:
            api_log.flush()
            raise AssertionError(
                "API 启动失败："
                + (tmp_path / "live-api.log").read_text(encoding="utf-8", errors="replace")[-3000:]
            )
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=2) as http:
                return (await http.get(f"http://127.0.0.1:{port}/health")).status_code == 200
        except httpx.HTTPError:
            return False

    try:
        await wait_until(ready, timeout=60)
        model = SteppedModel(
            steps=[
                lambda _: _call(
                    "delegate_task",
                    {
                        "objective": "T1：在 Kali 工作区生成并核对基线证据",
                        "background": "Main 随即休眠；Worker 可在授权内自主推进新方向。",
                    },
                    "live-delegate-t1",
                ),
                lambda _: final_text("Main 已委派 T1 并让出资源。"),
            ]
        )
        monkeypatch.setenv("XIAOMI_API_KEY", "synthetic-never-send")
        monkeypatch.setattr(factory, "build_chat_model", lambda *_a, **_kw: model)
        runner = AgentRunner(database=database, settings=live, owner="live-loop")
        async with database.transaction() as db:
            parent = await SessionRepository(db).create(
                project_id=None,
                title="live work item loop",
                scope_snapshot={},
                policy_snapshot={},
                execution_mode="ultra",
            )
            run = await create_run(
                db,
                session_id=parent.id,
                objective="真实执行链验收",
                provider_id="xiaomi",
                model_name="mimo-v2.6-pro",
                config_snapshot={"execution_mode": "ultra"},
            )
            await create_for_run(db, run, run.objective)
            session_id, run_id = parent.id, run.id
        outcome = await runner.step(only_run_id=run_id)
        assert outcome is not None and outcome.status is RunStatus.COMPLETED, outcome

        async with database.session() as db:
            run = await db.get(RunRow, run_id)
            assert run is not None and run.mission_id is not None
            mission_id = run.mission_id
            mission = await db.get(MissionRow, mission_id)
            assert mission is not None and mission.status == "active"
            assert mission.execution_run_id == run_id
            t1 = await db.scalar(
                select(AgentDelegationRow).where(AgentDelegationRow.mission_id == mission_id)
            )
            assert t1 is not None
            t1_id, t1_context = t1.id, t1.context_id

        manager = DelegationManager(database, live, session_id, run_id)
        # T2 必须在 T1 仍在执行时被提出：完成后的 Worker 通道按设计已关闭。
        try:
            await wait_until(lambda: _running(manager, t1_id), timeout=60, interval=0.1)
        except AssertionError:
            last = await manager.refresh(t1_id)
            api_log.flush()
            raise AssertionError(
                f"T1 未进入执行状态：{last.model_dump()}\n--- worker ---\n"
                + log_path.read_text(encoding="utf-8", errors="replace")[-2000:]
                + "\n--- api ---\n"
                + (tmp_path / "live-api.log").read_text(encoding="utf-8", errors="replace")[-3000:]
            ) from None

        async with database.session() as db:
            t1_row = await db.get(AgentDelegationRow, t1_id)
            assert t1_row is not None and t1_row.a2a_task_id and t1_row.worker_id
            payload = {
                "tool": "work_item",
                "tool_call_id": "live-t2-create",
                "phase": "step",
                "arguments": {
                    "action": "create",
                    "objective": "T2：独立核对 T1 留下的原始证据",
                    "background": "T1 执行中发现的新方向；不依赖 Main 审批。",
                    "notify_main_on_completion": True,
                },
                "task_id": t1_row.a2a_task_id,
                "worker_id": t1_row.worker_id,
                "context_id": str(t1_row.context_id),
            }
            url = f"http://127.0.0.1:{port}/api/internal/delegations/{t1_id}/tools"
            async with httpx.AsyncClient(trust_env=False, timeout=30) as http:
                response = await http.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {worker_signature(t1_id, payload)}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                )
        assert response.status_code == 200, response.text
        created = response.json()
        assert created.get("ok") is True and created["created"] is True, created
        work_item_id = UUID(created["work_item"]["id"])

        # 同一活跃 Worker 直接切换执行 T2：不新建 A2A 任务，真实 Executor 动作归属 T2。
        async with httpx.AsyncClient(trust_env=False, timeout=30) as http:
            async def inline(action: str, call_id: str, arguments: dict[str, Any],
                             *, step: int = 0, work_item: UUID | None = work_item_id,
                             phase: str = "step", tool: str = "work_item", result=None) -> dict[str, Any]:
                body = {
                    "tool": tool,
                    "tool_call_id": call_id,
                    "phase": phase,
                    "arguments": arguments,
                    "task_id": t1_row.a2a_task_id,
                    "worker_id": t1_row.worker_id,
                    "context_id": str(t1_row.context_id),
                    **({"work_item_id": str(work_item)} if work_item else {}),
                    **({"result": result} if result is not None else {}),
                    **({"step": step} if step else {}),
                }
                reply = await http.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {worker_signature(t1_id, body)}",
                        "Content-Type": "application/json",
                    },
                    json=body,
                )
                assert reply.status_code == 200, reply.text
                return reply.json()

            activated = await inline(
                "activate", "live-t2-activate", {"action": "activate", "work_item_id": str(work_item_id)}
            )
            assert activated.get("ok") is True, activated
            inline_attempt = UUID(activated["attempt_id"])
            assert inline_attempt != t1_id
            begin = await inline(
                "begin", "live-t2-bash", {"command": f"printf {marker_t2}"},
                tool="bash", phase="begin",
            )
            assert begin["workspace"]
            step = await inline(
                "step", "live-t2-bash", {"action": "bash", "command": f"printf {marker_t2}"},
                tool="bash", step=1,
            )
            for _ in range(40):
                if not step.get("pending"):
                    break
                await asyncio.sleep(0.25)
                step = await inline(
                    "poll",
                    "live-t2-bash",
                    {"operation_id": step["operation_id"]},
                    tool="bash",
                    phase="poll",
                )
            assert not step.get("pending") and marker_t2 in step["data"]["output"], step
            await inline(
                "finish", "live-t2-bash", {}, tool="bash", phase="finish",
                result={"content": [{"type": "text", "text": marker_t2}]},
            )
            finished = await inline(
                "finish",
                "live-t2-finish",
                {
                    "action": "finish",
                    "work_item_id": str(work_item_id),
                    "summary": "T2 由活跃 Worker 在同一上下文中真实执行",
                },
            )
            assert finished.get("ok") is True, finished
            spawned = await inline(
                "create",
                "live-t3-create",
                {
                    "action": "create",
                    "objective": "T3：由运行时另行启动的执行实例完成",
                    "notify_main_on_completion": True,
                },
                work_item=None,
            )
            assert spawned.get("ok") is True, spawned
            spawned_item_id = UUID(spawned["work_item"]["id"])
        async with database.session() as db:
            item = await db.get(WorkItemRow, work_item_id)
            attempt = await db.get(AgentDelegationRow, inline_attempt)
            assert item is not None and attempt is not None
            assert item.state == "completed" and attempt.state == "completed"
            assert item.result_trust == "verified"
            assert attempt.context_id == t1_row.context_id
            inline_ops = list(
                (
                    await db.scalars(
                        select(ToolOperationRow).where(
                            ToolOperationRow.execution_context["agent_delegation_id"].astext
                            == str(inline_attempt)
                        )
                    )
                ).all()
            )
        assert inline_ops and all(
            operation.execution_context.get("work_item_id") == str(work_item_id)
            for operation in inline_ops
        )

        t1_done = await wait_until(lambda: _settled(manager, t1_id), timeout=120)
        assert t1_done.state == "completed", t1_done.model_dump()

        started = await start_ready_work_items(database, live)
        assert len(started) == 1, started
        attempt_id = started[0]
        async with database.session() as db:
            attempt = await db.get(AgentDelegationRow, attempt_id)
            assert attempt is not None
            assert attempt.work_item_id == spawned_item_id and attempt.id != t1_id
            assert attempt.context_id != t1_context
            attempt_run_id = attempt.parent_run_id
        t2_manager = DelegationManager(database, live, session_id, attempt_run_id)
        t2_done = await wait_until(lambda: _settled(t2_manager, attempt_id), timeout=180)
        assert t2_done.state == "completed", t2_done.model_dump()
        assert t2_done.result_artifact_id is not None

        async with database.session() as db:
            item = await db.get(WorkItemRow, spawned_item_id)
            assert item is not None
            assert item.state == "completed"
            assert item.result_artifact_id == t2_done.result_artifact_id
            operations = list(
                (
                    await db.scalars(
                        select(ToolOperationRow).where(
                            ToolOperationRow.execution_context["agent_delegation_id"].astext
                            == str(attempt_id)
                        )
                    )
                ).all()
            )
            assert operations, "T2 必须留下真实工具操作"
            assert all(operation.status in {"succeeded", "failed"} for operation in operations)
            artifacts = list(
                (
                    await db.scalars(
                        select(ArtifactRow).where(
                            ArtifactRow.source_operation_id.in_(
                                [operation.operation_id for operation in operations]
                            )
                        )
                    )
                ).all()
            )
            assert artifacts, "真实输出必须落为 Artifact"
            events = list(
                (
                    await db.scalars(
                        select(MissionEventRow).where(
                            MissionEventRow.mission_id == mission_id,
                            MissionEventRow.kind == "work_item_result",
                        )
                    )
                ).all()
            )
            assert len(events) >= 1
            assert spawned_item_id in {UUID(event.payload["work_item_id"]) for event in events}
            t1_operations = await db.scalar(
                select(func.count())
                .select_from(ToolOperationRow)
                .where(
                    ToolOperationRow.execution_context["agent_delegation_id"].astext == str(t1_id)
                )
            )
        assert t1_operations and t1_operations > 0, "T1 自身也必须有独立操作记录"
        assert await dispatch_due_missions(database), "重要结果必须能唤醒 Main"
    finally:
        worker.stop()
        worker.log.close()
        api.terminate()
        api.wait(timeout=20)
        api_log.close()
