"""同一活跃 Worker 顺序执行多个 Work Item 的最小实现。

不是递归创建 Agent，也不是复制历史消息：仍然是一个 A2A 任务、一个 Pi 进程、
一个 Kali 工作区，但每次切到某个 Work Item 时，控制端登记一个**内联执行尝试**
（复用 `AgentDelegationRow`），后续工具操作与结果都归属该尝试。

边界：
- 主委派仍负责 Executor 授权与 fence；内联尝试只做归属与预算记账；
- 内联尝试没有独立的 A2A 任务，因此不参与 A2A 对账与自动重提交；
- 主委派终结时，未结算的内联尝试一并结算，不伪装成仍在执行。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

from sqlalchemy import or_, select, true, update
from sqlalchemy.ext.asyncio import AsyncSession

from agent_workbench.contracts.delegation import TERMINAL_DELEGATIONS
from agent_workbench.contracts.enums import ErrorCode
from agent_workbench.contracts.errors import ApiError
from agent_workbench.domain.missions import MISSION_ACTIVE
from agent_workbench.domain.work_items import (
    WORK_ITEM_QUEUED,
    WORK_ITEM_RUNNING,
    WORK_ITEM_TERMINAL_STATES,
    projection,
    settle_for_attempt,
)
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.persistence.repositories import ArtifactRepository
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    MissionRow,
    ToolOperationRow,
    WorkItemRow,
)

INLINE_MARKER = "inline_attempt"
#: 宿主 Worker 当前是否把工具执行绑定在该尝试上。deactivate 只撤销绑定，
#: 不结算尝试本身；重新 activate 同一 Work Item 会恢复原 Attempt。
INLINE_ACTIVE = "inline_active"


def inline_attempt_id(work_item_id: UUID, main_id: UUID, number: int = 1) -> UUID:
    return uuid5(work_item_id, f"inline:{main_id}:{number}")


def is_active(row: AgentDelegationRow) -> bool:
    # 旧记录没有该标记：按原语义视为仍然活跃，避免升级后误伤进行中的执行。
    return row.authorization_snapshot.get(INLINE_ACTIVE, True) is not False


async def child_attempt_ids(db: AsyncSession, main: AgentDelegationRow) -> list[UUID]:
    """主委派的全部内联尝试 ID（含已结算记录），用于父子操作归属查询。"""
    if main.mission_id is None:
        return []
    rows = await db.execute(
        select(AgentDelegationRow.id).where(
            AgentDelegationRow.mission_id == main.mission_id,
            AgentDelegationRow.authorization_snapshot[INLINE_MARKER].astext == "true",
            AgentDelegationRow.authorization_snapshot["main_delegation_id"].astext
            == str(main.id),
        )
    )
    return [row[0] for row in rows.all()]


async def unresolved_operations(db: AsyncSession, attempt: AgentDelegationRow) -> int:
    """该内联尝试尚未核对出终态的叶子操作数；本地状态不能替代远端确认。"""
    from sqlalchemy import func

    return int(
        await db.scalar(
            select(func.count())
            .select_from(ToolOperationRow)
            .where(
                ToolOperationRow.execution_context["agent_delegation_id"].astext
                == str(attempt.id),
                or_(ToolOperationRow.execution_context["parent_worker_operation"].astext.is_not(None),
                    ToolOperationRow.execution_context["mcp_server_id"].astext.is_not(None)),
                ToolOperationRow.status.not_in({"succeeded", "failed", "cancelled"}),
            )
        )
        or 0
    )


async def _lock_mission(db: AsyncSession, mission_id: UUID) -> MissionRow:
    from agent_workbench.domain.work_items import _lock_mission as lock_mission

    return await lock_mission(db, mission_id)


async def _inline_attempts(
    db: AsyncSession,
    main: AgentDelegationRow,
    *,
    open_only: bool = True,
    active_only: bool = False,
) -> list[AgentDelegationRow]:
    if main.mission_id is None:
        return []
    stmt = select(AgentDelegationRow).where(
        AgentDelegationRow.mission_id == main.mission_id,
        AgentDelegationRow.authorization_snapshot[INLINE_MARKER].astext == "true",
        AgentDelegationRow.authorization_snapshot["main_delegation_id"].astext == str(main.id),
    )
    if open_only:
        stmt = stmt.where(AgentDelegationRow.state.not_in(TERMINAL_DELEGATIONS))
    if active_only:
        # 缺省视为活跃：兼容升级前创建、尚未写入 inline_active 的开放尝试。
        stmt = stmt.where(
            AgentDelegationRow.authorization_snapshot[INLINE_ACTIVE].astext.is_distinct_from(
                "false"
            )
        )
    return list((await db.scalars(stmt)).all())


async def activate(
    db: AsyncSession,
    *,
    main: AgentDelegationRow,
    mission: MissionRow,
    work_item_id: UUID,
    settings: Any,
) -> dict[str, Any]:
    """把主 Worker 的活动归属切到某个 Work Item，并返回该尝试的可用额度。

    对同一宿主 Worker + 同一 Work Item 重复调用是幂等的：已有开放尝试原样返回，
    只刷新认领与控制版本；不会因为重试产生第二个 Attempt。
    """
    if main.mission_id is None:
        raise ApiError(ErrorCode.CONFLICT, "只有长期 Mission 内可以切换 Work Item")
    locked_mission = await _lock_mission(db, mission.id)
    if locked_mission.status != MISSION_ACTIVE:
        raise ApiError(ErrorCode.CONFLICT, "Mission 已关闭，不能切换 Work Item")
    item = await db.scalar(
        select(WorkItemRow)
        .where(WorkItemRow.id == work_item_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if item is None or item.mission_id != locked_mission.id:
        raise ApiError(ErrorCode.NOT_FOUND, "Work Item 不存在或不属于该 Mission")
    if item.state in WORK_ITEM_TERMINAL_STATES:
        raise ApiError(ErrorCode.CONFLICT, "Work Item 已结束")
    now = datetime.now(UTC)
    open_attempts = await _inline_attempts(db, main)
    active_attempts = [row for row in open_attempts if is_active(row)]
    existing = next((row for row in open_attempts if row.work_item_id == item.id), None)
    other_attempt = await db.scalar(select(AgentDelegationRow.id).where(
        AgentDelegationRow.work_item_id == item.id,
        AgentDelegationRow.state.not_in(TERMINAL_DELEGATIONS),
        AgentDelegationRow.id != existing.id if existing else true(),
    ).limit(1))
    if other_attempt is not None:
        raise ApiError(ErrorCode.CONFLICT, "Work Item 已有未结算的执行尝试")
    held_by_other = (
        item.claimed_by_delegation_id is not None
        and item.claimed_by_delegation_id not in {main.id, existing.id if existing else None}
        and (item.claim_expires_at is None or item.claim_expires_at > now)
        and item.state != WORK_ITEM_QUEUED
    )
    if held_by_other:
        raise ApiError(ErrorCode.CONFLICT, "Work Item 已被其他执行者认领")
    if existing is None:
        if active_attempts:
            # 同一宿主 Worker 同时只能有一个当前执行绑定。
            raise ApiError(
                ErrorCode.CONFLICT,
                "同一 Worker 已激活另一个 Work Item，请先 finish 或 deactivate",
            )
    elif not is_active(existing) and active_attempts:
        raise ApiError(
            ErrorCode.CONFLICT,
            "同一 Worker 当前绑定在另一个 Work Item，请先 deactivate",
        )

    if existing is not None:
        row = existing
        # 重新进入：把授权快照拉到当前 Mission 控制版本；已失效的旧尝试不会被恢复。
        row.authorization_snapshot = {
            **row.authorization_snapshot,
            INLINE_ACTIVE: True,
            "mission_owner_generation": locked_mission.execution_owner_generation,
            "mission_control_version": locked_mission.execution_control_version,
            "owner_generation": locked_mission.execution_owner_generation,
            "control_version": locked_mission.execution_control_version,
            "work_item_grant": {
                **row.authorization_snapshot.get("work_item_grant", {}),
                "claim_version": int(item.claim_version or 0),
            },
        }
        row.updated_at = now
    else:
        number = int(item.attempt_count or 0) + 1
        attempt_id = inline_attempt_id(item.id, main.id, number)
        row = await db.get(AgentDelegationRow, attempt_id)
        if row is not None and row.state in TERMINAL_DELEGATIONS:
            # 同一编号的旧尝试已结束：用下一个编号，不复活旧身份。
            number += 1
            attempt_id = inline_attempt_id(item.id, main.id, number)
            row = await db.get(AgentDelegationRow, attempt_id)
        if row is None:
            if main.context_id is None or main.a2a_task_id is None:
                raise ApiError(ErrorCode.CONFLICT, "主 Worker 尚未建立可归属的执行身份")
            row = AgentDelegationRow(
                id=attempt_id,
                mission_id=locked_mission.id,
                work_item_id=item.id,
                parent_session_id=main.parent_session_id,
                parent_run_id=locked_mission.execution_run_id or main.parent_run_id,
                parent_tool_call_id=f"inline:{main.id}:{item.id}:{number}",
                request_digest=str(uuid5(attempt_id, "inline-attempt")),
                context_id=main.context_id,
                handoff_snapshot={
                    **{
                        key: main.handoff_snapshot.get(key)
                        for key in (
                            "evidence_access",
                            "collaboration_access",
                            "graph_access",
                            "execution_access",
                        )
                    },
                    "inline": True,
                },
                context_refs=list(main.context_refs or []),
                objective=item.objective,
                authorization_snapshot={
                    "inline_attempt": True,
                    INLINE_ACTIVE: True,
                    "main_delegation_id": str(main.id),
                    "worker_task_id": main.a2a_task_id,
                    "worker_id": main.worker_id,
                    "mission_id": str(locked_mission.id),
                    "mission_owner_generation": locked_mission.execution_owner_generation,
                    "mission_control_version": locked_mission.execution_control_version,
                    "owner_generation": locked_mission.execution_owner_generation,
                    "control_version": locked_mission.execution_control_version,
                    "tool_allowlist": list(
                        main.authorization_snapshot.get("tool_allowlist", [])
                    ),
                    "executor_access": bool(
                        main.authorization_snapshot.get("executor_access")
                    ),
                    "work_item_grant": {
                        "work_item_id": str(item.id),
                        "inline": True,
                        "max_operations": int(item.max_operations),
                        "claim_version": int(item.claim_version or 0) + 1,
                    },
                },
                state="working",
                summary="",
                # 内联尝试没有独立 A2A 任务；任务身份保存在授权快照里用于一致性核对。
                a2a_task_id=None,
                worker_id=main.worker_id,
                cancel_requested=False,
            )
            db.add(row)
            item.attempt_count = number
    item.state = WORK_ITEM_RUNNING
    item.claimed_by_delegation_id = row.id
    item.claim_version = int(item.claim_version or 0) + 1
    item.claim_expires_at = now + timedelta(
        seconds=max(60, int(settings.work_item_claim_seconds))
    )
    item.updated_at = now
    await db.flush()
    return {
        "ok": True,
        "attempt_id": str(row.id),
        "work_item": projection(item),
        "objective": item.objective,
        "background": item.background,
        "evidence_refs": list(item.evidence_refs or []),
        "remaining_operations": max(0, int(item.max_operations) - int(item.operations_used)),
        "reused": existing is not None,
    }


async def deactivate(
    db: AsyncSession, *, main: AgentDelegationRow
) -> dict[str, Any]:
    """把工具执行归属切回主委派；不结算 Work Item，也不释放认领。

    这是服务端持久状态，不只是 Node 内存指针：撤销后同一 Work Item 的工具调用
    不再取得归属，必须重新 activate 才会恢复原 Attempt。
    """
    active = await _inline_attempts(db, main, active_only=True)
    previous: AgentDelegationRow | None = active[0] if active else None
    for row in active:
        row.authorization_snapshot = {
            **row.authorization_snapshot,
            INLINE_ACTIVE: False,
        }
        row.updated_at = datetime.now(UTC)
    await db.flush()
    return {
        "ok": True,
        "active_work_item_id": None,
        "deactivated_work_item_id": (
            str(previous.work_item_id) if previous and previous.work_item_id else None
        ),
        "attempt_id": str(previous.id) if previous else None,
    }


async def finish(
    db: AsyncSession,
    *,
    main: AgentDelegationRow,
    work_item_id: UUID,
    summary: str,
    settings: Any,
) -> dict[str, Any]:
    """由当前活跃 Worker 结束某个 Work Item，并写入可追溯的结果工件。

    重复调用（例如工具回执丢失后的重试）返回同一个结果，不会重复写工件或重复结算。
    """
    item = await db.scalar(
        select(WorkItemRow)
        .where(WorkItemRow.id == work_item_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if item is None or item.mission_id != main.mission_id:
        raise ApiError(ErrorCode.NOT_FOUND, "Work Item 不存在或不属于该 Mission")
    attempt = await db.scalar(
        select(AgentDelegationRow)
        .where(
            AgentDelegationRow.work_item_id == work_item_id,
            AgentDelegationRow.authorization_snapshot["main_delegation_id"].astext
            == str(main.id),
        )
        .order_by(AgentDelegationRow.created_at.desc())
        .limit(1)
        .with_for_update()
    )
    if attempt is None:
        raise ApiError(ErrorCode.CONFLICT, "当前 Worker 没有该 Work Item 的执行尝试")
    if attempt.state == "completed":
        # 幂等：上次 finish 已写入结果，直接返回同一工件。
        if is_active(attempt):
            attempt.authorization_snapshot = {
                **attempt.authorization_snapshot,
                INLINE_ACTIVE: False,
            }
            await db.flush()
        return {
            "ok": True,
            "already_finished": True,
            "work_item": projection(item),
            "result_artifact_id": (
                str(attempt.result_artifact_id) if attempt.result_artifact_id else None
            ),
        }
    if attempt.cancel_requested:
        raise ApiError(ErrorCode.CONFLICT, "取消中的工作必须先完成执行结算")
    if await unresolved_operations(db, attempt):
        raise ApiError(ErrorCode.CONFLICT, "仍有未结算操作，不能完成工作")
    if attempt.state in TERMINAL_DELEGATIONS:
        raise ApiError(ErrorCode.CONFLICT, "该 Work Item 的内联尝试已结束，不能重复 finish")
    other_active = [
        row
        for row in await _inline_attempts(db, main, active_only=True)
        if row.id != attempt.id
    ]
    if other_active:
        raise ApiError(
            ErrorCode.CONFLICT,
            "同一 Worker 当前绑定在另一个 Work Item，请先 deactivate",
        )
    operation_ids = [
        row.operation_id
        for row in (
            await db.scalars(
                select(ToolOperationRow)
                .where(
                    ToolOperationRow.execution_context["agent_delegation_id"].astext
                    == str(attempt.id)
                )
                .order_by(ToolOperationRow.created_at)
                .limit(64)
            )
        ).all()
    ]
    artifact_ids = (
        [
            str(value)
            for value in (
                await db.scalars(
                    select(ArtifactRow.id)
                    .where(ArtifactRow.source_operation_id.in_(operation_ids))
                    .limit(32)
                )
            ).all()
        ]
        if operation_ids
        else []
    )
    payload = {
        "work_item_id": str(item.id),
        "objective": item.objective,
        "summary": summary[:4000],
        "context_id": str(main.context_id) if main.context_id else None,
        "inline": True,
        "evidence_refs": list(item.evidence_refs or []),
        "operation_ids": [str(value) for value in operation_ids[:32]],
        "artifact_ids": artifact_ids,
        "note": "同一活跃 Worker 的内联执行结果；正文是 Worker 的说明，不是独立验证。",
    }
    import json

    stored = ArtifactStore(settings).write_bytes(
        json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        media_type="application/json",
        captured_by=f"pi-worker:{main.worker_id}",
        source_operation=f"inline:{attempt.id}",
    )
    artifact_id = uuid5(attempt.id, "inline-result")
    existing_artifact = await db.get(ArtifactRow, artifact_id)
    if existing_artifact is not None:
        if existing_artifact.sha256 != stored.sha256:
            raise ApiError(ErrorCode.CONFLICT, "同一 Work Item 的结果内容不可覆盖")
        artifact = existing_artifact
    else:
        artifact = await ArtifactRepository(db).create(
            artifact_id=artifact_id,
            sha256=stored.sha256,
            byte_size=stored.byte_size,
            media_type=stored.media_type,
            relative_key=stored.relative_key,
            session_id=main.parent_session_id,
            source_operation_id=None,
            sensitivity="internal",
            availability="available",
            captured_at=stored.captured_at,
            captured_by_identity=f"pi-worker:{main.worker_id}",
            summary="Worker 内联执行结果（未独立验证）",
        )
    attempt.state = "completed"
    attempt.authorization_snapshot = {
        **attempt.authorization_snapshot,
        INLINE_ACTIVE: False,
    }
    attempt.summary = summary[:4000]
    attempt.result_artifact_id = artifact.id
    attempt.updated_at = datetime.now(UTC)
    await db.flush()
    await settle_for_attempt(db, attempt)
    return {"ok": True, "work_item": projection(item), "result_artifact_id": str(artifact.id)}


async def settle_open_for_main(db: AsyncSession, main: AgentDelegationRow) -> None:
    """主委派终结时结算未完成的内联尝试；不把仍在运行的工作说成已完成。"""
    outcome = (
        "cancelled"
        if main.state == "cancelled"
        else "unknown"
        if main.state == "unknown"
        else "failed"
    )
    from sqlalchemy import func

    for row in await _inline_attempts(db, main):
        row.authorization_snapshot = {
            **row.authorization_snapshot,
            INLINE_ACTIVE: False,
        }
        if outcome == "cancelled":
            unresolved = await unresolved_operations(db, row)
            if unresolved:
                # 本地只发出了停止请求；远端叶子操作还没有终态证据。
                row.state = "unknown"
                row.cancel_requested = True
                row.diagnostic = "inline_cancel_unconfirmed"
                row.summary = "取消已请求，但内联操作尚未确认停止；结果需核对，不自动重发"
            else:
                row.state = "cancelled"
                row.cancel_requested = True
                row.summary = "主 Worker 已取消；内联执行一并停止"
        else:
            executed = int(
                await db.scalar(
                    select(func.count())
                    .select_from(ToolOperationRow)
                    .where(
                        ToolOperationRow.execution_context["agent_delegation_id"].astext
                        == str(row.id)
                    )
                )
                or 0
            )
            if executed == 0:
                # 没有真实副作用：允许重新安排，不需要 Main 审批。
                row.state = "failed"
                row.diagnostic = "inline_worker_stopped_no_effect"
                row.summary = "主 Worker 在产生工具操作前结束；任务可重新安排"
            else:
                # 已经发生过真实操作：保留原身份等待核对，不自动重发。
                row.state = "unknown"
                row.diagnostic = "inline_worker_stopped_after_operations"
                row.summary = "主 Worker 在已有工具操作后结束；结果需核对，不自动重发"
        row.updated_at = datetime.now(UTC)
        await db.flush()
        await settle_for_attempt(db, row)


async def find_active(
    db: AsyncSession, main: AgentDelegationRow, work_item_id: UUID
) -> AgentDelegationRow | None:
    return await db.scalar(
        select(AgentDelegationRow).where(
            AgentDelegationRow.work_item_id == work_item_id,
            AgentDelegationRow.authorization_snapshot["main_delegation_id"].astext
            == str(main.id),
            AgentDelegationRow.authorization_snapshot[INLINE_ACTIVE].astext.is_distinct_from(
                "false"
            ),
            AgentDelegationRow.state.not_in(TERMINAL_DELEGATIONS),
            AgentDelegationRow.cancel_requested.is_(False),
        )
    )


async def mark_in_flight(db: AsyncSession, attempt: AgentDelegationRow, work_item_id: UUID) -> None:
    """保证操作归属只落在仍归属于该 Work Item 的尝试上。"""
    if attempt.work_item_id != work_item_id:
        raise ApiError(ErrorCode.CONFLICT, "内联尝试与 Work Item 不匹配")
    await db.execute(
        update(AgentDelegationRow)
        .where(AgentDelegationRow.id == attempt.id)
        .values(updated_at=datetime.now(UTC))
    )
