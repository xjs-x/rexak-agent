"""真实本地 Node/A2A + 真实 Kali Executor 的内联 T1→T2→T1 联调。

模型侧是确定性脚本（真实供应商余额 402，不能冒充自主决策）；其余全部真实：
API 进程、Node A2A Worker、WorkerStore、remoteTools 输出归属、Kali Executor 命令。
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select

from agent_workbench.config.settings import REPO_ROOT
from agent_workbench.contracts.delegation import DelegationInput
from agent_workbench.domain.agent_delegations import DelegationManager
from agent_workbench.domain.missions import create_for_run
from agent_workbench.domain.run_state import create_run
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.persistence.repositories import SessionRepository
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    ToolOperationRow,
    WorkItemRow,
)

pytestmark = [
    pytest.mark.integration,
    pytest.mark.real_executor,
    pytest.mark.skipif(
        os.environ.get("REXAK_REAL_NODE_KALI") != "1",
        reason="Set REXAK_REAL_NODE_KALI=1 to run the real Node/A2A/Kali inline flow",
    ),
]

TOKEN = "inline-live-node-kali-token-0123456789"


def free_port() -> int:
    with socket.socket() as bound:
        bound.bind(("127.0.0.1", 0))
        return int(bound.getsockname()[1])


async def wait_until(predicate, *, timeout: float = 120.0, interval: float = 0.2):
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        value = await predicate()
        if value:
            return value
        await asyncio.sleep(interval)
    raise AssertionError("inline live flow timed out")


def process_env(extra: dict[str, str]) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items()
           if key.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "COMSPEC", "HOME", "USERPROFILE",
                              "USERNAME", "HOMEDRIVE", "HOMEPATH"}
           or key.upper().startswith(("WORKBENCH_EXECUTOR_", "REXAK_KALI_"))}
    env.update(extra)
    env["PYTHONIOENCODING"] = "utf-8"
    return env


async def test_inline_t1_t2_t1_real_node_a2a_kali(database, settings, tmp_path):
    assert settings.executor_host, "需要真实 Kali Executor"
    live = settings.model_copy(update={
        "ultra_worker_token": TOKEN, "ultra_worker_execution_enabled": True,
    })
    worker_port, api_port = free_port(), free_port()
    worker_url = f"http://127.0.0.1:{worker_port}"
    live.ultra_worker_url = worker_url

    session_id, run_id, mission_id = uuid4(), uuid4(), uuid4()
    t2_id = uuid4()
    async with database.transaction() as db:
        parent = await SessionRepository(db).create(
            project_id=None, title="inline real node kali", execution_mode="ultra",
            scope_snapshot={}, policy_snapshot={},
        )
        session_id = parent.id
        run = await create_run(db, session_id=session_id, objective="inline T1/T2 ownership",
                               provider_id="mock", model_name="scripted-inline", config_snapshot={"execution_mode": "ultra"})
        run_id = run.id
        run.status, run.owner, run.owner_generation = "running", "inline-live", 1
        from datetime import UTC, datetime, timedelta
        run.lease_until = datetime.now(UTC) + timedelta(minutes=10)
        mission = await create_for_run(db, run, run.objective)
        mission_id = mission.id
        # 预登记 T2，宿主 T1 通过 work_item activate 直接进入内联执行。
        db.add(WorkItemRow(
            id=t2_id, mission_id=mission_id, session_id=session_id, origin_delegation_id=None,
            objective="内联 T2：在真实 Kali 生成 T2-ONLY-OK", background="由真实 Node 工具包装器执行",
            idempotency_key="inline-live-t2", request_digest=hashlib.sha256(b"inline-live-t2").hexdigest(),
            max_operations=8, operations_used=0, attempt_count=0, max_attempts=2,
            state="queued", notify_main_on_completion=False, claim_version=0,
        ))

    worker_log = (tmp_path / "inline-worker.log").open("wb")
    api_log = (tmp_path / "inline-api.log").open("wb")
    node = shutil.which("node")
    assert node and (REPO_ROOT / "worker" / "test" / "inline-live-harness.ts").exists()
    worker = subprocess.Popen(
        [node, "--import", "tsx", "test/inline-live-harness.ts"],
        cwd=REPO_ROOT / "worker",
        env=process_env({
            "REXAK_WORKER_DATABASE_URL": live.database_url.replace("postgresql+psycopg://", "postgresql://"),
            "REXAK_WORKER_TOKEN": TOKEN, "REXAK_WORKER_CONTROL_URL": f"http://127.0.0.1:{api_port}",
            "REXAK_WORKER_PORT": str(worker_port), "REXAK_INLINE_T2_ID": str(t2_id),
        }),
        stdout=worker_log, stderr=worker_log,
    )
    api = subprocess.Popen(
        [sys.executable, "-m", "agent_workbench.cli", "api", "--port", str(api_port)],
        cwd=REPO_ROOT,
        env={**process_env({
            "WORKBENCH_ULTRA_WORKER_TOKEN": TOKEN,
            "WORKBENCH_ULTRA_WORKER_EXECUTION_ENABLED": "true",
            "WORKBENCH_ULTRA_WORKER_URL": worker_url,
        }), "WORKBENCH_DATABASE_URL": live.database_url, "WORKBENCH_DATA_ROOT": str(live.data_root)},
        stdout=api_log, stderr=api_log,
    )

    async def health(url: str, headers: dict[str, str] | None = None):
        if worker.poll() is not None:
            worker_log.flush()
            raise AssertionError("Worker 启动失败：" + (tmp_path / "inline-worker.log").read_text(encoding="utf-8", errors="replace")[-3000:])
        if api.poll() is not None:
            api_log.flush()
            raise AssertionError("API 启动失败：" + (tmp_path / "inline-api.log").read_text(encoding="utf-8", errors="replace")[-3000:])
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=2) as http:
                return (await http.get(url, headers=headers or {})).status_code == 200
        except httpx.HTTPError:
            return False

    try:
        await wait_until(lambda: health(f"{worker_url}/health", {"Authorization": f"Bearer {TOKEN}"}), timeout=60)
        await wait_until(lambda: health(f"http://127.0.0.1:{api_port}/health"), timeout=60)
        manager = DelegationManager(database, live, session_id, run_id)
        t1 = await manager.delegate(
            "inline-live-t1",
            DelegationInput(
                objective=f"T1：先在真实 Kali 生成 T1-BASE-OK，再内联激活 T2（work_item_id={t2_id}），返回后生成 T1-FINAL-OK",
                background="Merge 前真实链路验收；T2 必须使用自己的输出归属。",
            ),
            owner="inline-live", generation=1, control_version=0,
        )
        t1_id = t1.id

        saw_t2_active = False
        while True:
            t1 = await manager.refresh(t1_id)
            async with database.session() as db:
                attempt = await db.scalar(select(AgentDelegationRow).where(AgentDelegationRow.work_item_id == t2_id))
                if attempt is not None and (attempt.authorization_snapshot or {}).get("inline_active") is True:
                    saw_t2_active = True
            if t1.state in {"completed", "failed", "cancelled", "rejected"}:
                break
            await asyncio.sleep(0.15)
        assert t1.state == "completed", t1.model_dump()
        assert saw_t2_active, "父任务刷新期间必须观察到活跃的内联 T2"

        async with database.session() as db:
            t2_item = await db.get(WorkItemRow, t2_id)
            attempt = await db.scalar(select(AgentDelegationRow).where(AgentDelegationRow.work_item_id == t2_id))
            assert t2_item is not None and t2_item.state == "completed"
            assert attempt is not None and attempt.state == "completed"
            assert (attempt.authorization_snapshot or {}).get("inline_active") is False
            assert attempt.result_artifact_id is not None
            operations = list((await db.scalars(select(ToolOperationRow).where(ToolOperationRow.run_id == run_id))).all())
            t1_row = await db.get(AgentDelegationRow, t1_id)
            assert t1_row is not None and t1_row.result_artifact_id is not None
            t1_ops = [op for op in operations if (op.execution_context or {}).get("agent_delegation_id") == str(t1_id)]
            t2_ops = [op for op in operations if (op.execution_context or {}).get("agent_delegation_id") == str(attempt.id)]
            assert any("bash" in op.tool_name for op in t1_ops)
            assert any("bash" in op.tool_name for op in t2_ops)
            assert all(op.status == "succeeded" for op in t1_ops + t2_ops), [(op.tool_name, op.status) for op in t1_ops + t2_ops]

            store = ArtifactStore(live)
            t1_artifact = await db.get(ArtifactRow, t1_row.result_artifact_id)
            t2_artifact = await db.get(ArtifactRow, attempt.result_artifact_id)
            assert t1_artifact is not None and t2_artifact is not None
            t1_data = json.loads(store.read_bytes(t1_artifact.relative_key))
            t2_data = json.loads(store.read_bytes(t2_artifact.relative_key))
            t1_refs = {str(ref.get("artifact_id")) for ref in t1_data.get("output_refs", [])}
            t2_refs = {str(value) for value in t2_data.get("artifact_ids", [])}
            t2_artifact_ids = {str(a) for op in t2_ops for a in (op.result_artifact_ids or [])}
            t1_operation_artifacts = {str(a) for op in t1_ops for a in (op.result_artifact_ids or [])}
            assert t2_refs and t2_refs <= set(t2_data.get("artifact_ids", []))
            assert not (t2_refs & t1_operation_artifacts)
            assert t1_refs and t1_refs <= t1_operation_artifacts
            assert not (t1_refs & t2_artifact_ids)
            assert "T2-ONLY-OK" in json.dumps(t2_data, ensure_ascii=False)
            assert "T2-ONLY-OK" not in json.dumps(t1_data, ensure_ascii=False)
            assert "T1-FINAL-OK" in t1_data.get("summary", "") or "T1-FINAL-OK" in json.dumps(t1_data, ensure_ascii=False)
    finally:
        for process in (api, worker):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
        api_log.close()
        worker_log.close()
