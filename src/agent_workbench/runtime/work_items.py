"""Work Item → 真实执行尝试（复用 AgentDelegation）与 A2A 提交。

调度器只在 Mission 开放、没有未结算尝试、且存在空闲执行槽位时启动尝试。
Main 是否存活不参与判断：长期执行锚点仍由 Mission 固定。
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid5

import httpx
from sqlalchemy import select

from agent_workbench.config.settings import Settings
from agent_workbench.contracts.delegation import WorkerTaskPackage
from agent_workbench.domain.agent_delegations import _locked_delegation
from agent_workbench.execution.a2a_worker import (
    A2AWorkerClient,
    WorkerSubmissionUnknown,
    WorkerUnavailable,
)
from agent_workbench.integrations.mcp import server_grants
from agent_workbench.persistence.db import Database
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    MissionRow,
    RunRow,
    SessionRow,
    WorkItemRow,
)

logger = logging.getLogger(__name__)

TRANSPORT_ERRORS = (
    httpx.HTTPError,
    WorkerUnavailable,
    WorkerSubmissionUnknown,
    OSError,
    ValueError,
)


async def reserve_attempt(
    db: Database, settings: Settings, work_item_id: UUID
) -> UUID | None:
    """在事务内占用一次执行尝试；返回尝试（Delegation）ID。

    授权快照在**本次尝试创建时**从 Session 与 Mission 重新构造，
    不复用任何旧实例的快照或执行身份。
    """
    from agent_workbench.domain.work_items import (
        WORK_ITEM_READY_STATES,
        WORK_ITEM_RUNNING,
        active_attempt_count,
    )

    async with db.transaction() as session:
        mission_id = await session.scalar(
            select(WorkItemRow.mission_id).where(WorkItemRow.id == work_item_id)
        )
        if mission_id is None:
            return None
        from agent_workbench.domain.work_items import _lock_mission

        mission = await _lock_mission(session, mission_id)
        item = await session.scalar(
            select(WorkItemRow)
            .where(WorkItemRow.id == work_item_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if mission is None or item is None or mission.status != "active":
            return None
        if item.state not in WORK_ITEM_READY_STATES or mission.execution_run_id is None:
            return None
        existing = await session.scalar(
            select(AgentDelegationRow.id).where(
                AgentDelegationRow.work_item_id == item.id,
                AgentDelegationRow.state.not_in({"completed", "failed", "cancelled", "rejected"}),
            )
        )
        if existing is not None:
            return None
        parent = await session.scalar(
            select(SessionRow).where(SessionRow.id == mission.session_id).with_for_update()
        )
        anchor = await session.get(RunRow, mission.execution_run_id)
        if parent is None or anchor is None or parent.status == "deleted":
            return None
        if await active_attempt_count(session, mission.id) >= settings.mission_work_item_slots:
            return None
        number = int(item.attempt_count) + 1
        if number > int(item.max_attempts):
            return None
        attempt_id = uuid5(item.id, f"attempt:{number}")
        row = await session.get(AgentDelegationRow, attempt_id)
        if row is not None and row.state not in {"intent"}:
            return None
        if row is None:
            context_id = uuid5(attempt_id, "pi-context:v1")
            sources = []
            for value in item.evidence_refs or []:
                artifact = await session.get(ArtifactRow, UUID(str(value)))
                if (
                    artifact is None
                    or artifact.session_id != mission.session_id
                    or artifact.availability != "available"
                ):
                    continue
                sources.append(
                    {
                        "artifact_id": str(artifact.id),
                        "sha256": artifact.sha256,
                        "byte_size": artifact.byte_size,
                        "media_type": artifact.media_type,
                        "captured_at": artifact.captured_at.isoformat(),
                        "source_operation_id": (
                            str(artifact.source_operation_id)
                            if artifact.source_operation_id
                            else None
                        ),
                    }
                )
            # 方式一：已验证的提出者历史可以作为新任务的初始消息；
            # 它仍是新实例、新 context_id、新执行台账，不等于复用存活 Agent。
            resume_from = None
            if item.reuse_source_context and item.origin_delegation_id is not None:
                source = await session.get(AgentDelegationRow, item.origin_delegation_id)
                from agent_workbench.domain.agent_delegations import (
                    resumable_history_available,
                )

                if (
                    source is not None
                    and source.mission_id == mission.id
                    and source.parent_session_id == parent.id
                    and resumable_history_available(source)
                ):
                    resume_from = source.id
            objective = item.objective
            background = item.background or ""
            if item.origin_delegation_id is not None:
                background = (
                    background
                    + f"\n本任务由 Worker 委派 {item.origin_delegation_id} 在执行中发现并提出；"
                    "请独立复核证据，不要把它当作已确认事实。"
                )
            if item.origin_delegation_id is not None and item.origin_delegation_id != item.claimed_by_delegation_id:
                background = background + (
                    f"\n当前认领者：{item.claimed_by_delegation_id}；"
                    "认领身份只表示负责关系，不代表继承原执行实例的授权。"
                )
            payload = WorkerTaskPackage.model_validate(
                {
                    "objective": objective,
                    "background": background[:8000],
                    "context_refs": [UUID(str(value)) for value in item.evidence_refs or []],
                    "context_sources": sources[:16],
                    "context_id": context_id,
                    "session_id": parent.id,
                    "resume_from_delegation_id": resume_from,
                    "evidence_access": "session_read_v1",
                    "trace_access": "mission_trace_v1",
                    "capability_access": "catalog_v1",
                    "collaboration_access": "collaboration_v1",
                    "graph_access": (
                        "session_graph_read_v1" if settings.session_graph_enabled else None
                    ),
                    "execution_access": (
                        "pi_tools_v1" if settings.ultra_worker_execution_enabled else None
                    ),
                }
            ).model_dump(mode="json")
            allowlist = (
                ["read", "bash", "edit", "write", "grep", "find", "skill_script"]
                if settings.ultra_worker_execution_enabled
                else ["mock_observe"]
            )
            row = AgentDelegationRow(
                id=attempt_id,
                mission_id=mission.id,
                work_item_id=item.id,
                parent_session_id=parent.id,
                parent_run_id=anchor.id,
                parent_tool_call_id=f"work-item:{item.id}:{number}",
                # 尝试身份由 Work Item 与该次尝试共同决定，重放不会产生第二个实例。
                request_digest=str(uuid5(attempt_id, "work-item-attempt")),
                context_id=context_id,
                handoff_snapshot=payload,
                context_refs=[str(value) for value in item.evidence_refs or []],
                objective=item.objective,
                authorization_snapshot={
                    "scope": parent.scope_snapshot,
                    "policy": parent.policy_snapshot,
                    "identity_id": (
                        str(parent.active_identity_id) if parent.active_identity_id else None
                    ),
                    "owner_generation": mission.execution_owner_generation,
                    "control_version": mission.execution_control_version,
                    "mission_id": str(mission.id),
                    "mission_owner_generation": mission.execution_owner_generation,
                    "mission_control_version": mission.execution_control_version,
                    "work_item_grant": {
                        "work_item_id": str(item.id),
                        "max_operations": int(item.max_operations),
                        "operations_used_at_start": int(item.operations_used),
                        "attempt": number,
                        "claim_version": int(item.claim_version),
                        "context_resume_from": str(resume_from) if resume_from else None,
                        "context_reuse": "messages_only" if resume_from else None,
                    },
                    "mcp_servers": server_grants(settings, "worker"),
                    "tool_allowlist": allowlist
                    + ["list_evidence", "read_evidence", "report_finding", "publish_observation", "send_worker_message", "mcp_client", "work_item",
                       "list_worker_traces", "search_worker_traces", "get_worker_trace"]
                    + (
                        ["graph_overview", "graph_query", "read_shared_graph"]
                        if settings.session_graph_enabled
                        else []
                    ),
                    "executor_access": settings.ultra_worker_execution_enabled,
                },
                state="intent",
                summary="",
                cancel_requested=False,
            )
            session.add(row)
            item.attempt_count = number
        item.state = WORK_ITEM_RUNNING
        item.claimed_by_delegation_id = attempt_id
        item.claim_version = int(item.claim_version) + 1
        item.claim_expires_at = datetime.now(UTC) + timedelta(
            seconds=max(60, settings.work_item_claim_seconds)
        )
        await session.flush()
        return attempt_id


async def submit_attempt(db: Database, settings: Settings, attempt_id: UUID) -> None:
    from agent_workbench.domain.agent_delegations import DelegationManager
    from agent_workbench.domain.work_items import settle_for_attempt
    from agent_workbench.execution.a2a_worker import classify_submit_error

    async with db.transaction() as session:
        row = await _locked_delegation(session, attempt_id)
        if row is None or row.state != "intent":
            return
        row.state = "submitting"
        payload = dict(row.handoff_snapshot or {})
        parent_session_id, parent_run_id = row.parent_session_id, row.parent_run_id
    try:
        async with A2AWorkerClient(settings) as client:
            task = await client.submit(attempt_id, payload)
    except TRANSPORT_ERRORS as exc:
        verdict = classify_submit_error(exc)
        if verdict == "unknown":
            # 请求可能已送达：保留原 Attempt 与请求身份，立即按 request_id 对账。
            # 绝不在这里新建第二个执行实例。
            await _reconcile_unknown_submission(db, settings, attempt_id, exc)
            return
        async with db.transaction() as session:
            current = await _locked_delegation(session, attempt_id)
            if current is not None and current.state == "submitting":
                current.state = "failed"
                current.diagnostic = f"work_item_start_failed:{type(exc).__name__}"[:256]
                current.summary = (
                    "执行实例确定未启动（请求没有送达或被远端明确拒绝）；任务可重新安排。"
                )
                await settle_for_attempt(session, current)
        logger.warning(
            "work_item_attempt_submit_failed",
            extra={"attempt_id": str(attempt_id), "verdict": verdict, "error": type(exc).__name__},
        )
        return
    await DelegationManager(db, settings, parent_session_id, parent_run_id).project_attempt(
        attempt_id, task
    )


async def _reconcile_unknown_submission(
    db: Database, settings: Settings, attempt_id: UUID, exc: BaseException
) -> None:
    """按稳定请求 ID 对账"可能已送达"的提交；不改写既有 Operation 身份。"""
    from agent_workbench.domain.agent_delegations import DelegationManager

    async with db.transaction() as session:
        row = await _locked_delegation(session, attempt_id)
        if row is None or row.state != "submitting":
            return
        row.diagnostic = f"work_item_submit_uncertain:{type(exc).__name__}"[:256]
        row.summary = "提交回执丢失；保留原请求身份等待对账，不重复创建执行实例。"
        parent_session_id, parent_run_id = row.parent_session_id, row.parent_run_id
    manager = DelegationManager(db, settings, parent_session_id, parent_run_id)
    try:
        record = await manager.refresh(attempt_id)
        if record.state == "unknown" and (record.diagnostic or "").startswith(
            "request_not_observed"
        ):
            # 远端从未观察到该请求：尝试身份与 Operation 均未产生，可如实标记 unknown。
            from agent_workbench.domain.work_items import settle_for_attempt

            async with db.transaction() as session:
                current = await _locked_delegation(session, attempt_id)
                if current is not None:
                    await settle_for_attempt(session, current)
    except Exception as reconcile_exc:
        logger.warning(
            "work_item_submit_reconcile_failed",
            extra={"attempt_id": str(attempt_id), "error_type": type(reconcile_exc).__name__},
        )
        return
    logger.warning(
        "work_item_submit_uncertain",
        extra={"attempt_id": str(attempt_id), "error": type(exc).__name__},
    )


async def submit_pending_intents(db: Database, settings: Settings, *, limit: int = 4) -> list[UUID]:
    """补提交"已占用尝试但从未提交"的 Work Item 尝试（进程崩溃窗口）。

    `intent` 在提交前落库、提交时先改成 `submitting`；因此 intent 一定没有
    发出过 A2A 请求，重试不会产生第二个外部副作用。
    """
    async with db.session() as session:
        rows = list(
            (
                await session.scalars(
                    select(AgentDelegationRow.id)
                    .join(MissionRow, MissionRow.id == AgentDelegationRow.mission_id)
                    .where(
                        AgentDelegationRow.state == "intent",
                        AgentDelegationRow.work_item_id.is_not(None),
                        MissionRow.status == "active",
                    )
                    .order_by(AgentDelegationRow.created_at)
                    .limit(limit)
                )
            ).all()
        )
    submitted: list[UUID] = []
    for attempt_id in rows:
        try:
            await submit_attempt(db, settings, attempt_id)
            submitted.append(attempt_id)
        except Exception as exc:
            logger.warning(
                "work_item_intent_submit_error",
                extra={"attempt_id": str(attempt_id), "error_type": type(exc).__name__},
            )
    return submitted


async def start_ready_work_items(
    db: Database, settings: Settings, *, limit: int = 4
) -> list[UUID]:
    """为可执行 Work Item 启动真实执行尝试。Main 无需存活。"""
    from agent_workbench.domain.work_items import ready_for_attempt

    started = await submit_pending_intents(db, settings, limit=limit)
    async with db.session() as session:
        # 多取一些候选：某个 Mission 槽位已满时不能挡住其他 Mission 的启动。
        candidates = await ready_for_attempt(session, limit=max(8, limit * 4))
    for work_item_id in candidates:
        if len(started) >= limit:
            break
        try:
            attempt_id = await reserve_attempt(db, settings, work_item_id)
            if attempt_id is None:
                continue
            await submit_attempt(db, settings, attempt_id)
            started.append(attempt_id)
        except Exception as exc:
            # 单个任务的故障不能阻塞其它 Work Item；状态留在数据库，下一轮按规则核对。
            logger.warning(
                "work_item_start_error",
                extra={
                    "work_item_id": str(work_item_id),
                    "error_type": type(exc).__name__,
                },
            )
    return started
