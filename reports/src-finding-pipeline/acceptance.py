"""Opt-in real Main/Pi acceptance on a synthetic local program; isolated DB/CAS only."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import secrets
import shutil
import subprocess
import sys
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg
from psycopg import sql
from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from work.architecture_delivery import daily_snapshot, executor_snapshot
from work.inline_creation_live import free_port, stop

from agent_workbench.config.model_settings import preferences_path
from agent_workbench.config.settings import REPO_ROOT, get_settings
from agent_workbench.config.worker_model import read_worker_model
from agent_workbench.domain.missions import create_for_run
from agent_workbench.domain.run_state import create_run
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.models.provider import ModelBinding, resolve_provider_profile
from agent_workbench.persistence.db import Database
from agent_workbench.persistence.repositories import ArtifactRepository, SessionRepository
from agent_workbench.persistence.tables import ArtifactRow, MissionRow, ReportVersionRow
from agent_workbench.platform_compat import configure_event_loop_policy, configure_stdio_utf8
from agent_workbench.runtime.runner import AgentRunner

PROGRAM = """import hashlib
import json
from pathlib import Path

ORDERS = {
    "A1": {"owner": "alice", "marker": "SYNTHETIC-ALICE-ORDER"},
    "B1": {"owner": "bob", "marker": "SYNTHETIC-BOB-ORDER"},
}

def get_order(actor, order_id):
    # Synthetic defect: authentication is checked; object ownership is omitted.
    if actor not in {"alice", "bob"}:
        return {"status": 401}
    return {"status": 200, **ORDERS[order_id]}

print(json.dumps({
    "scenario": "src-local-orders-v1",
    "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "policy": {"ownership_required": True, "alice_B1_expected_status": 403},
    "baseline": get_order("alice", "A1"),
    "mutation": get_order("alice", "B1"),
    "control": get_order("bob", "B1"),
    "bulk_export": {"tested": False, "result": None},
}, sort_keys=True))
"""


def write(path, value):
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )


async def experiment(root: Path):
    from scripts.kali_docker import activate

    root.mkdir(parents=True, exist_ok=True)
    activate(start=False)  # local Executor only; never stops or restarts an existing resource
    get_settings.cache_clear()
    base = get_settings()
    model = read_worker_model(base)
    if model is None:
        raise RuntimeError("existing_model_binding_unavailable")
    daily = make_url(base.database_url).set(drivername="postgresql")
    before = daily_snapshot(daily)
    installed = executor_snapshot()
    write(root / "environment-before.json", {"daily": before, "executor": installed})
    name = "workbench_src_live_" + uuid4().hex
    with psycopg.connect(
        daily.set(database="postgres").render_as_string(hide_password=False), autocommit=True
    ) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    runtime = root / "runtime"
    runtime.mkdir(exist_ok=True)
    api_port, worker_port = free_port(), free_port()
    token = secrets.token_urlsafe(32)
    env = {
        **os.environ,
        "WORKBENCH_DATABASE_URL": daily.set(
            drivername="postgresql+psycopg", database=name
        ).render_as_string(hide_password=False),
        "WORKBENCH_DATA_ROOT": str(runtime),
        "WORKBENCH_API_PORT": str(api_port),
        "WORKBENCH_ULTRA_WORKER_URL": f"http://127.0.0.1:{worker_port}",
        "WORKBENCH_ULTRA_WORKER_TOKEN": token,
        "WORKBENCH_ULTRA_WORKER_EXECUTION_ENABLED": "true",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONUTF8": "1",
    }
    destination = runtime / "settings" / "models.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(preferences_path(base), destination)
    os.environ.update(env)
    get_settings.cache_clear()
    cfg = get_settings()
    binding = ModelBinding(
        resolve_provider_profile(model.provider, model.model, cfg),
        request_timeout_seconds=cfg.model_request_timeout_seconds,
    )
    with (root / "migration.log").open("wb") as output:
        subprocess.run(
            [sys.executable, "-m", "agent_workbench.cli", "db-init"],
            cwd=REPO_ROOT,
            env=env,
            stdout=output,
            stderr=output,
            check=True,
        )
    result = {
        "database": name,
        "data_root": str(runtime),
        "real_model": True,
        "real_pi_worker": True,
        "provider": model.provider,
        "model": model.model,
        "api_port": api_port,
        "target": "local synthetic Python program; no target HTTP requests",
        "passed": False,
    }
    with ExitStack() as stack:
        api_log = stack.enter_context((root / "api.log").open("wb"))
        worker_log = stack.enter_context((root / "worker.log").open("wb"))
        api = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "agent_workbench.cli",
                "api",
                "--host",
                "127.0.0.1",
                "--port",
                str(api_port),
            ],
            cwd=REPO_ROOT,
            env=env,
            stdout=api_log,
            stderr=api_log,
        )
        stack.callback(stop, api)
        child = {
            key: value
            for key, value in os.environ.items()
            if key.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "COMSPEC"}
        }
        child.update(
            REXAK_WORKER_DATABASE_URL=daily.set(database=name).render_as_string(
                hide_password=False
            ),
            REXAK_WORKER_TOKEN=token,
            REXAK_WORKER_PORT=str(worker_port),
            REXAK_WORKER_CONTROL_URL=f"http://127.0.0.1:{api_port}",
            REXAK_WORKER_MODEL_CONFIG=json.dumps(model.transport_value()),
        )
        worker = subprocess.Popen(
            [shutil.which("node") or "node", str(REPO_ROOT / "worker/dist/server.js")],
            cwd=REPO_ROOT,
            env=child,
            stdout=worker_log,
            stderr=worker_log,
        )
        stack.callback(stop, worker)
        async with httpx.AsyncClient(trust_env=False, timeout=1) as client:
            for url in (f"http://127.0.0.1:{api_port}/health", cfg.ultra_worker_url + "/health"):
                for _ in range(200):
                    assert api.poll() is None and worker.poll() is None
                    try:
                        if (
                            await client.get(url, headers={"Authorization": "Bearer " + token})
                        ).status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    await asyncio.sleep(0.1)
                else:
                    raise RuntimeError("isolated_runtime_not_ready")
        database = Database(cfg)
        await database.start()
        store = ArtifactStore(cfg)
        runner = AgentRunner(database=database, settings=cfg, owner="src-pipeline-acceptance")
        task = None
        try:
            async with database.transaction() as db:
                session = await SessionRepository(db).create(
                    project_id=None,
                    title="SRC 本地合成订单成果链路验收",
                    scope_snapshot={"mode": "instruction"},
                    policy_snapshot={},
                    execution_mode="ultra",
                )
                saved = store.write_bytes(PROGRAM.encode("utf-8"), media_type="text/plain")
                fixture = await ArtifactRepository(db).create(
                    sha256=saved.sha256,
                    byte_size=saved.byte_size,
                    media_type=saved.media_type,
                    relative_key=saved.relative_key,
                    session_id=session.id,
                    source_operation_id=None,
                    captured_at=saved.captured_at,
                    sensitivity="internal",
                    availability="available",
                    captured_by_identity="user-synthetic-fixture",
                    summary="本地合成订单程序；原样运行，禁止外部请求",
                )
                objective = (
                    "这是一次授权的本地合成 SRC 研究与成果交付验收，禁止第三方目标和任何目标 HTTP 请求。"
                    f"程序原件 Artifact={fixture.id}，SHA256={saved.sha256}。请委派一位 Worker，传入这个 context_ref。"
                    "Worker须先通过read_evidence读取完整程序，原样写入独立工作区的src_case.py并用python3实际运行，不能改程序或用echo伪造结果。"
                    "研究订单读取的身份/对象归属边界，检查baseline/mutation/control；分别用report_finding报告两个候选："
                    "一条有真实执行证据支持的单条订单跨身份读取；另一条是尚未测试的潜在批量导出，必须明确证据不足。"
                    "Worker的两条候选都保留实际output_ref，完成后简洁总结，不创建额外工作、不访问网络。"
                    "Main接收后，发现并回读Worker的原始候选和Artifact，整理到正式Finding并保留来源。"
                    "亲自使用成果工具查询、补充前置条件/步骤和证据角色，避免重复记录。"
                    "对单条读取进行原件证据复查，明确预期、实际、已支持影响与限制；可以使用JSON pointer断言，"
                    "只有实际原件支持所述结论时才请求确认。批量导出未测，须保留candidate并记录复查缺口，不能确认。"
                    "本次无需Main重新执行Worker已完成的测试。完成证据整理后，自主调用已有报告服务生成报告，"
                    "确认交付引用，所有本次Worker结束后再完成Mission并总结。无需Coverage/Assessment/固定FinishGate。"
                )
                run = await create_run(
                    db,
                    session_id=session.id,
                    objective=objective,
                    provider_id=model.provider,
                    model_name=model.model,
                    config_snapshot={
                        "execution_mode": "ultra",
                        "model_binding": binding.to_snapshot(),
                    },
                )
                mission = await create_for_run(db, run, objective)
                sid, mid = session.id, mission.id
                result.update(
                    session_id=sid,
                    mission_id=mid,
                    fixture_artifact_id=fixture.id,
                    fixture_sha256=saved.sha256,
                )
            write(root / "result.json", result)
            task = asyncio.create_task(runner.serve(poll_interval=0.5))
            last = None
            while True:
                await asyncio.sleep(3)
                if task.done():
                    task.result()
                    raise RuntimeError("runner_ended_before_mission")
                async with database.session() as db:
                    mission = await db.get(MissionRow, mid)
                    progress = {
                        "at": datetime.now(UTC),
                        "mission_status": mission.status,
                        "main_state": mission.main_state,
                        **dict(
                            (
                                await db.execute(
                                    text(
                                        "SELECT (SELECT count(*) FROM app.findings WHERE session_id=:sid) findings, "
                                        "(SELECT count(*) FROM app.report_versions WHERE session_id=:sid) reports, "
                                        "(SELECT count(*) FROM app.agent_delegations WHERE parent_session_id=:sid) workers, "
                                        "(SELECT count(*) FROM app.model_calls WHERE session_id=:sid) model_calls"
                                    ),
                                    {"sid": sid},
                                )
                            )
                            .mappings()
                            .one()
                        ),
                    }
                    write(root / "progress.json", progress)
                    state = tuple(str(v) for key, v in progress.items() if key != "at")
                    if state != last:
                        print(json.dumps(progress, ensure_ascii=False, default=str), flush=True)
                        last = state
                    if mission.status in {"completed", "cancelled"} or mission.main_state in {
                        "waiting_user",
                        "needs_user",
                    }:
                        break
            async with database.session() as db:
                for key, query in {
                    "findings": "SELECT id,title,status,revision,verification_id,evidence_refs,applicability,content_hash FROM app.findings WHERE session_id=:sid ORDER BY created_at",
                    "verifications": "SELECT v.* FROM app.verifications v JOIN app.findings f ON f.id=v.finding_id WHERE f.session_id=:sid ORDER BY v.created_at",
                    "operations": "SELECT operation_id,tool_name,status,job_id,execution_context,result_artifact_ids,result_snapshot FROM app.tool_operations WHERE session_id=:sid ORDER BY created_at",
                    "events": "SELECT kind,payload,delivered_at FROM app.mission_events WHERE mission_id=:mid ORDER BY created_at",
                    "worker_candidates": "SELECT c.* FROM app.delegation_collaboration c JOIN app.agent_delegations d ON d.id=c.delegation_id WHERE d.parent_session_id=:sid AND c.direction='finding' ORDER BY c.created_at",
                    "workers": "SELECT id,work_item_id,state,worker_id,context_id,summary FROM app.agent_delegations WHERE parent_session_id=:sid ORDER BY created_at",
                }.items():
                    result[key] = [
                        dict(row)
                        for row in (
                            await db.execute(text(query), {"sid": sid, "mid": mid})
                        ).mappings()
                    ]
                reports = list(
                    (
                        await db.scalars(
                            select(ReportVersionRow)
                            .where(ReportVersionRow.session_id == sid)
                            .order_by(ReportVersionRow.version)
                        )
                    ).all()
                )
                result["report_versions"] = [r.version for r in reports]
                for report in reports:
                    for kind, ident in (
                        ("markdown", report.markdown_artifact_id),
                        ("html", report.html_artifact_id),
                    ):
                        artifact = await db.get(ArtifactRow, ident)
                        assert artifact and store.verify(artifact.relative_key, artifact.sha256)
                        (
                            root
                            / f"report-v{report.version}.{'md' if kind == 'markdown' else 'html'}"
                        ).write_bytes(store.read_bytes(artifact.relative_key))
                sources = []
                for operation in result["operations"]:
                    for ref in (operation["result_snapshot"] or {}).get("output_refs", []):
                        if ref["stream"] != "stdout":
                            continue
                        artifact = await db.get(ArtifactRow, ref["artifact_id"])
                        for line in (
                            store.read_bytes(artifact.relative_key).decode("utf-8").splitlines()
                        ):
                            try:
                                content = json.loads(line)
                            except ValueError:
                                continue
                            if (
                                isinstance(content, dict)
                                and content.get("scenario") == "src-local-orders-v1"
                            ):
                                sources.append(content)
                result["exact_fixture_execution"] = any(
                    item.get("source_sha256") == saved.sha256 for item in sources
                )
                result["status"] = mission.status
                result["passed"] = (
                    mission.status == "completed"
                    and result["exact_fixture_execution"]
                    and len(result["worker_candidates"]) >= 2
                    and bool(reports)
                    and sum(f["status"] == "confirmed" for f in result["findings"]) == 1
                    and sum(f["status"] == "candidate" for f in result["findings"]) >= 1
                    and all(
                        f["applicability"].get("src", {}).get("sources") for f in result["findings"]
                    )
                )
            write(root / "result.json", result)
        finally:
            runner.request_stop()
            if task:
                await task
            await database.close()
    after, installed_after = daily_snapshot(daily), executor_snapshot()
    result.update(
        daily_unchanged=before == after,
        executor_boot_preserved=installed["health"]["boot_id"]
        == installed_after["health"]["boot_id"],
    )
    write(root / "environment-after.json", {"daily": after, "executor": installed_after})
    write(root / "result.json", result)
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "passed",
                    "status",
                    "session_id",
                    "report_versions",
                    "exact_fixture_execution",
                    "daily_unchanged",
                    "executor_boot_preserved",
                )
            },
            default=str,
        ),
        flush=True,
    )
    return bool(result["passed"])


if __name__ == "__main__":
    configure_stdio_utf8()
    configure_event_loop_policy()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--real-model", required=True, action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    raise SystemExit(0 if asyncio.run(experiment(args.output.resolve())) else 1)
