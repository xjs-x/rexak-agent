"""持久 Work Item：提出、认领、移交、结算与执行尝试关联。

身份分层（不得混用）：
- Work Item 是"要做什么"，长期稳定，不随执行实例消亡；
- Claim 是"当前由谁负责"，用 `claimed_by_delegation_id` + `claim_version` 表达；
- Execution Attempt 是一次真实执行尝试，复用 `AgentDelegationRow`（`work_item_id`）；
- Operation 是真正发生的工具操作，仍在 `tool_operations` 台账。

本模块只做最小持久工作原语：不竞价、不评分、不匹配、不自动规划。
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from agent_workbench.contracts.delegation import TERMINAL_DELEGATIONS
from agent_workbench.contracts.enums import ErrorCode
from agent_workbench.contracts.errors import ApiError
from agent_workbench.domain.missions import MISSION_ACTIVE, record_event
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    MissionRow,
    SessionRow,
    WorkItemRow,
)

WORK_ITEM_QUEUED = "queued"
WORK_ITEM_CLAIMED = "claimed"
WORK_ITEM_RUNNING = "running"
WORK_ITEM_COMPLETED = "completed"
WORK_ITEM_FAILED = "failed"
WORK_ITEM_CANCELLED = "cancelled"
#: 执行结果不明：保留原 Operation 身份等待核对，绝不自动重发。
WORK_ITEM_UNKNOWN = "unknown"

WORK_ITEM_OPEN_STATES = frozenset({WORK_ITEM_QUEUED, WORK_ITEM_CLAIMED, WORK_ITEM_RUNNING})
WORK_ITEM_TERMINAL_STATES = frozenset(
    {WORK_ITEM_COMPLETED, WORK_ITEM_FAILED, WORK_ITEM_CANCELLED, WORK_ITEM_UNKNOWN}
)
#: 可以被调度器启动新执行尝试的状态；unknown 不在内。
WORK_ITEM_READY_STATES = frozenset({WORK_ITEM_QUEUED, WORK_ITEM_CLAIMED})


def _digest(payload: dict[str, Any]) -> str:
    return sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def projection(row: WorkItemRow) -> dict[str, Any]:
    return {
        "id": str(row.id),
        "mission_id": str(row.mission_id),
        "objective": row.objective,
        "background": row.background,
        "origin_kind": row.origin_kind,
        "origin_delegation_id": str(row.origin_delegation_id) if row.origin_delegation_id else None,
        "source_work_item_id": str(row.source_work_item_id) if row.source_work_item_id else None,
        "evidence_refs": list(row.evidence_refs or []),
        "state": row.state,
        "claimed_by_delegation_id": (
            str(row.claimed_by_delegation_id) if row.claimed_by_delegation_id else None
        ),
        "claim_version": row.claim_version,
        "claim_expires_at": row.claim_expires_at.isoformat() if row.claim_expires_at else None,
        "max_operations": row.max_operations,
        "operations_used": row.operations_used,
        "budget_state": row.budget_state,
        "result_trust": row.result_trust,
        "result_usable": row.result_trust == "verified",
        "attempt_count": row.attempt_count,
        "max_attempts": row.max_attempts,
        "reuse_source_context": row.reuse_source_context,
        "notify_main_on_completion": row.notify_main_on_completion,
        "result_artifact_id": str(row.result_artifact_id) if row.result_artifact_id else None,
        "result_summary": row.result_summary,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


async def _lock_mission(db: AsyncSession, mission_id: UUID) -> MissionRow:
    session_id = await db.scalar(select(MissionRow.session_id).where(MissionRow.id == mission_id))
    if session_id is not None:
        await db.scalar(select(SessionRow).where(SessionRow.id == session_id).with_for_update())
    mission = await db.scalar(
        select(MissionRow).where(MissionRow.id == mission_id).with_for_update()
        .execution_options(populate_existing=True)
    )
    if mission is None:
        raise ApiError(ErrorCode.NOT_FOUND, "Work Item 所属 Mission 不存在")
    return mission


async def _lock_work_item(db: AsyncSession, work_item_id: UUID) -> WorkItemRow:
    row = await db.scalar(
        select(WorkItemRow)
        .where(WorkItemRow.id == work_item_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if row is None:
        raise ApiError(ErrorCode.NOT_FOUND, "Work Item 不存在")
    return row


async def _require_participant(
    db: AsyncSession, delegation_id: UUID | None, mission_id: UUID
) -> AgentDelegationRow | None:
    if delegation_id is None:
        return None
    row = await db.get(AgentDelegationRow, delegation_id)
    if row is None or row.mission_id != mission_id:
        raise ApiError(ErrorCode.FORBIDDEN, "执行者不属于该 Mission")
    return row


async def active_attempt_count(db: AsyncSession, mission_id: UUID) -> int:
    """当前占用执行槽位的尝试数。unknown 仍占用，不因失联自动释放。"""
    return int(
        await db.scalar(
            select(func.count())
            .select_from(AgentDelegationRow)
            .where(
                AgentDelegationRow.mission_id == mission_id,
                AgentDelegationRow.work_item_id.is_not(None),
                AgentDelegationRow.state.not_in(TERMINAL_DELEGATIONS),
            )
        )
        or 0
    )


async def create(
    db: AsyncSession,
    *,
    mission_id: UUID,
    origin_delegation_id: UUID | None,
    objective: str,
    background: str = "",
    evidence_refs: list[UUID] | None = None,
    idempotency_key: str,
    source_work_item_id: UUID | None = None,
    max_operations: int,
    max_attempts: int = 2,
    notify_main_on_completion: bool = False,
    reuse_source_context: bool = False,
    claim_now: bool = False,
    claim_lease_seconds: int = 900,
    start_inline: bool = False,
) -> tuple[WorkItemRow, bool]:
    """按 (mission, idempotency_key) 幂等创建；同键不同参数明确冲突。

    start_inline 纳入请求身份，调用方在同一事务内完成内联绑定后才可提交。
    """
    objective = objective.strip()
    if not objective:
        raise ApiError(ErrorCode.VALIDATION_FAILED, "Work Item 目标不能为空白")
    if len(objective) > 4000 or len(background) > 8000:
        raise ApiError(ErrorCode.VALIDATION_FAILED, "Work Item 目标或背景过长")
    if not idempotency_key or len(idempotency_key) > 160:
        raise ApiError(ErrorCode.VALIDATION_FAILED, "Work Item 创建请求缺少稳定幂等键")
    # 锁顺序统一为 Mission → Work Item，避免与认领/结算交叉死锁。
    mission = await _lock_mission(db, mission_id)
    if mission.status != MISSION_ACTIVE:
        raise ApiError(ErrorCode.CONFLICT, "Mission 当前不接受新的 Work Item")
    origin = await _require_participant(db, origin_delegation_id, mission.id)
    refs = [str(item) for item in (evidence_refs or [])]
    if len(refs) > 16 or len(set(refs)) != len(refs):
        raise ApiError(ErrorCode.VALIDATION_FAILED, "证据引用数量无效或重复")
    for value in refs:
        try:
            artifact = await db.get(ArtifactRow, UUID(value))
        except (TypeError, ValueError):
            raise ApiError(ErrorCode.VALIDATION_FAILED, "证据引用不是有效工件 ID") from None
        if (
            artifact is None
            or artifact.session_id != mission.session_id
            or artifact.availability != "available"
        ):
            raise ApiError(ErrorCode.NOT_FOUND, "证据工件不属于当前 Session 或不可用")
    if source_work_item_id is not None:
        source = await db.get(WorkItemRow, source_work_item_id)
        if source is None or source.mission_id != mission.id:
            raise ApiError(ErrorCode.VALIDATION_FAILED, "来源 Work Item 不属于该 Mission")
    payload = {
        "objective": objective,
        "background": background,
        "evidence_refs": sorted(refs),
        "source_work_item_id": str(source_work_item_id) if source_work_item_id else None,
        "max_operations": int(max_operations),
        "notify_main_on_completion": bool(notify_main_on_completion),
        "reuse_source_context": bool(reuse_source_context),
    }
    # 默认调用沿用原摘要；显式内联意图属于创建请求身份。
    if start_inline:
        payload["start_inline"] = True
    digest = _digest(payload)
    existing = await db.scalar(
        select(WorkItemRow)
        .where(
            WorkItemRow.mission_id == mission.id,
            WorkItemRow.idempotency_key == idempotency_key,
        )
        .with_for_update()
    )
    if existing is not None:
        if existing.request_digest != digest:
            raise ApiError(ErrorCode.IDEMPOTENCY_KEY_REUSED, "同一创建请求的 Work Item 参数冲突")
        return existing, False
    # 登记与执行槽位解耦：没有空闲槽位只影响启动，不影响登记有价值的新工作。
    requested = max(1, int(max_operations))
    if mission.operations_budget is None:
        granted, budget_state = requested, "per_item"
    else:
        remaining = max(0, int(mission.operations_budget) - int(mission.operations_allocated or 0))
        granted = min(requested, remaining)
        if granted <= 0:
            granted, budget_state = 0, "exhausted"
        else:
            budget_state = "allocated"
            mission.operations_allocated = int(mission.operations_allocated or 0) + granted
    row = WorkItemRow(
        id=uuid4(),
        mission_id=mission.id,
        session_id=mission.session_id,
        objective=objective,
        background=background,
        origin_kind="worker" if origin is not None else "main",
        origin_delegation_id=origin.id if origin is not None else None,
        source_work_item_id=source_work_item_id,
        evidence_refs=sorted(refs),
        idempotency_key=idempotency_key,
        request_digest=digest,
        state=WORK_ITEM_QUEUED,
        claimed_by_delegation_id=None,
        claim_version=0,
        claim_expires_at=None,
        max_operations=granted,
        budget_state=budget_state,
        max_attempts=max(1, int(max_attempts)),
        notify_main_on_completion=bool(notify_main_on_completion),
        reuse_source_context=bool(reuse_source_context),
    )
    db.add(row)
    try:
        await db.flush()
    except IntegrityError as exc:
        # 并发同键创建由唯一约束裁决；事务本身已不可用，由调用方回滚后重读。
        raise ApiError(ErrorCode.CONFLICT, "同一创建请求正在并发处理，请重试读取") from exc
    if claim_now and origin is not None:
        row.claimed_by_delegation_id = origin.id
        row.claim_version = 1
        row.claim_expires_at = datetime.now(UTC) + timedelta(
            seconds=max(60, int(claim_lease_seconds))
        )
        row.state = WORK_ITEM_CLAIMED
        row.updated_at = datetime.now(UTC)
        await db.flush()
    return row, True


async def claim(
    db: AsyncSession, *, work_item_id: UUID, delegation_id: UUID, lease_seconds: int
) -> WorkItemRow:
    mission_id = await db.scalar(select(WorkItemRow.mission_id).where(WorkItemRow.id == work_item_id))
    if mission_id is None:
        raise ApiError(ErrorCode.NOT_FOUND, "Work Item 不存在")
    mission = await _lock_mission(db, mission_id)
    row = await _lock_work_item(db, work_item_id)
    if mission.status != MISSION_ACTIVE:
        raise ApiError(ErrorCode.CONFLICT, "Mission 已关闭，不能认领 Work Item")
    await _require_participant(db, delegation_id, mission.id)
    if row.state in WORK_ITEM_TERMINAL_STATES:
        raise ApiError(ErrorCode.CONFLICT, "Work Item 已结束")
    now = datetime.now(UTC)
    held = (
        row.claimed_by_delegation_id is not None
        and row.claimed_by_delegation_id != delegation_id
        and (row.claim_expires_at is None or row.claim_expires_at > now)
    )
    if held:
        raise ApiError(ErrorCode.CONFLICT, "Work Item 已被其他执行者认领")
    row.claimed_by_delegation_id = delegation_id
    row.claim_version += 1
    row.claim_expires_at = now + timedelta(seconds=max(60, lease_seconds))
    if row.state == WORK_ITEM_QUEUED:
        row.state = WORK_ITEM_CLAIMED
    row.updated_at = datetime.now(UTC)
    await db.flush()
    return row


async def release(db: AsyncSession, *, work_item_id: UUID, delegation_id: UUID) -> WorkItemRow:
    row = await _lock_work_item(db, work_item_id)
    if row.claimed_by_delegation_id != delegation_id:
        raise ApiError(ErrorCode.FORBIDDEN, "只有当前认领者可以释放 Work Item")
    if row.state != WORK_ITEM_CLAIMED:
        raise ApiError(ErrorCode.CONFLICT, "只有尚未执行的认领可以释放")
    row.claimed_by_delegation_id = None
    row.claim_expires_at = None
    row.state = WORK_ITEM_QUEUED
    row.updated_at = datetime.now(UTC)
    await db.flush()
    return row


async def cancel(db: AsyncSession, *, work_item_id: UUID, delegation_id: UUID) -> WorkItemRow:
    row = await _lock_work_item(db, work_item_id)
    if delegation_id not in {row.claimed_by_delegation_id, row.origin_delegation_id}:
        raise ApiError(ErrorCode.FORBIDDEN, "只有认领者或提出者可以取消 Work Item")
    if row.state in WORK_ITEM_TERMINAL_STATES:
        return row
    row.updated_at = datetime.now(UTC)
    attempts = list(
        (
            await db.scalars(
                select(AgentDelegationRow).where(
                    AgentDelegationRow.work_item_id == row.id,
                    AgentDelegationRow.state.not_in(TERMINAL_DELEGATIONS),
                )
            )
        ).all()
    )
    for attempt in attempts:
        if attempt.authorization_snapshot.get("inline_attempt") is True:
            from agent_workbench.domain.work_item_inline import unresolved_operations

            attempt.cancel_requested = True
            if await unresolved_operations(db, attempt):
                attempt.state = "cancel_requested"
                attempt.diagnostic = "inline_cancel_unconfirmed"
                continue
            attempt.state = "cancelled"
            attempt.updated_at = datetime.now(UTC)
            await db.flush()
            await settle_for_attempt(db, attempt)
            continue
        attempt.cancel_requested = True
        if attempt.state != "cancel_requested":
            attempt.state = "cancel_requested"
    if not attempts:
        row.state = WORK_ITEM_CANCELLED
        row.completed_at = row.completed_at or datetime.now(UTC)
    await db.flush()
    return row


async def settle_for_attempt(
    db: AsyncSession, delegation: AgentDelegationRow
) -> WorkItemRow | None:
    """执行尝试到达终态时结算 Work Item；不改写旧尝试的用量与证据归属。"""
    if delegation.work_item_id is None:
        return None
    row = await _lock_work_item(db, delegation.work_item_id)
    if row.state in {WORK_ITEM_COMPLETED, WORK_ITEM_CANCELLED}:
        return row
    state = delegation.state
    # 远端执行状态未知优先于本地取消意图：不能把"已请求停止"写成"已经停止"。
    if state == "unknown":
        row.state = WORK_ITEM_UNKNOWN
        row.result_trust = "none"
        row.completed_at = row.completed_at or datetime.now(UTC)
    elif delegation.cancel_requested or state in {"cancelled", "rejected"}:
        row.state = WORK_ITEM_CANCELLED
    elif state == "completed":
        row.state = WORK_ITEM_COMPLETED
        row.result_artifact_id = delegation.result_artifact_id
        row.result_summary = (delegation.summary or "")[:4000]
        diagnostic = delegation.diagnostic or ""
        if delegation.result_artifact_id is not None:
            row.result_trust = "verified"
        elif diagnostic.startswith("invalid_worker_artifact"):
            # 远端执行确实结束了，但结果不能采信；不能用 completed 冒充可信完成。
            row.result_trust = "invalid"
        else:
            row.result_trust = "none"
    elif state == "failed":
        diagnostic = delegation.diagnostic or ""
        # 明确失败（实例没有启动/提交被拒绝）可以重新安排；结果不明不放回队列。
        definite = diagnostic.startswith("submission_rejected") or (
            bool(diagnostic) and "uncertain" not in diagnostic and "unknown" not in diagnostic
        )
        if definite and row.attempt_count < row.max_attempts:
            row.state = WORK_ITEM_QUEUED
            row.claimed_by_delegation_id = None
            row.claim_expires_at = None
        else:
            row.state = WORK_ITEM_FAILED
    elif state in {"cancelled", "rejected"}:
        row.state = WORK_ITEM_CANCELLED
    else:
        # accepted/working 等：交由下一次核对，不在这里猜结论。
        return row
    if row.state in WORK_ITEM_TERMINAL_STATES:
        row.completed_at = row.completed_at or datetime.now(UTC)
        if row.state != WORK_ITEM_COMPLETED and row.result_trust == "pending":
            row.result_trust = "none"
    # 显式赋值避免 onupdate 服务端表达式在会话外触发延迟加载。
    row.updated_at = datetime.now(UTC)
    await db.flush()
    if row.state in WORK_ITEM_TERMINAL_STATES:
        mission = await db.get(MissionRow, row.mission_id)
        if mission is not None and mission.status == MISSION_ACTIVE:
            from agent_workbench.domain.missions import _schedule_idle_review

            # 全部工作静止时只产生一次复核机会；仍活跃时该调用立即返回。
            await _schedule_idle_review(db, mission, delegation.parent_run_id)
    if row.notify_main_on_completion and row.state in {
        WORK_ITEM_COMPLETED,
        WORK_ITEM_FAILED,
        WORK_ITEM_CANCELLED,
    }:
        mission = await db.get(MissionRow, row.mission_id)
        if mission is not None:
            await record_event(
                db,
                mission,
                kind="work_item_result",
                event_id=uuid5(row.id, f"result:{row.attempt_count}:{row.state}"),
                source_delegation_id=delegation.id,
                payload={
                    "work_item_id": str(row.id),
                    "state": row.state,
                    "objective": row.objective[:500],
                    "summary": row.result_summary[:2000],
                    "result_artifact_id": (
                        str(row.result_artifact_id) if row.result_artifact_id else None
                    ),
                    "result_trust": row.result_trust,
                    "delegation_id": str(delegation.id),
                    "attempt_count": row.attempt_count,
                },
            )
    return row


async def read(db: AsyncSession, work_item_id: UUID) -> WorkItemRow:
    row = await db.get(WorkItemRow, work_item_id)
    if row is None:
        raise ApiError(ErrorCode.NOT_FOUND, "Work Item 不存在")
    return row


async def list_for_mission(
    db: AsyncSession,
    mission_id: UUID,
    *,
    states: list[str] | None = None,
    limit: int = 50,
    before: tuple[datetime, UUID] | None = None,
    newest_first: bool = False,
) -> list[WorkItemRow]:
    """列出 Mission 的工作项；分页游标是 (created_at, id)，避免刷新时重复或漏项。"""
    from sqlalchemy import and_, or_

    stmt = select(WorkItemRow).where(WorkItemRow.mission_id == mission_id)
    if states:
        stmt = stmt.where(WorkItemRow.state.in_(states))
    if before is not None:
        created_at, item_id = before
        if newest_first:
            stmt = stmt.where(
                or_(
                    WorkItemRow.created_at < created_at,
                    and_(WorkItemRow.created_at == created_at, WorkItemRow.id < item_id),
                )
            )
        else:
            stmt = stmt.where(
                or_(
                    WorkItemRow.created_at > created_at,
                    and_(WorkItemRow.created_at == created_at, WorkItemRow.id > item_id),
                )
            )
    order = (
        (WorkItemRow.created_at.desc(), WorkItemRow.id.desc())
        if newest_first
        else (WorkItemRow.created_at, WorkItemRow.id)
    )
    return list((await db.scalars(stmt.order_by(*order).limit(limit))).all())


async def count_for_mission(
    db: AsyncSession, mission_id: UUID, *, states: list[str] | None = None
) -> int:
    stmt = select(func.count()).select_from(WorkItemRow).where(WorkItemRow.mission_id == mission_id)
    if states:
        stmt = stmt.where(WorkItemRow.state.in_(states))
    return int((await db.scalar(stmt)) or 0)


async def ready_for_attempt(db: AsyncSession, *, limit: int = 8) -> list[UUID]:
    """可启动新执行尝试的 Work Item，按 Mission 轮转返回，避免单一 Mission 长期占据候选前缀。

    这里只做"谁现在可以启动"的公平排序；是否真的有槽位仍由 `reserve_attempt`
    在同一行锁下判定，槽位不足不会阻止登记，也不会让其它 Mission 饥饿。
    """
    active_attempt = (
        select(AgentDelegationRow.id)
        .where(
            AgentDelegationRow.work_item_id == WorkItemRow.id,
            AgentDelegationRow.state.not_in(TERMINAL_DELEGATIONS),
        )
        .exists()
    )
    # 每个 Mission 先取最早的若干条，再做跨 Mission 轮转；全局排序后截断会让
    # 满槽 Mission 的旧记录长期挤掉其他 Mission 的可运行工作。
    per_mission = max(8, limit)
    ranked = (
        select(
            WorkItemRow.id.label("item_id"),
            WorkItemRow.mission_id.label("mission_id"),
            WorkItemRow.created_at.label("created_at"),
            func.row_number()
            .over(
                partition_by=WorkItemRow.mission_id,
                order_by=(WorkItemRow.created_at, WorkItemRow.id),
            )
            .label("rank"),
        )
        .join(MissionRow, MissionRow.id == WorkItemRow.mission_id)
        .where(
            WorkItemRow.state.in_(WORK_ITEM_READY_STATES),
            MissionRow.status == MISSION_ACTIVE,
            WorkItemRow.budget_state != "exhausted",
            WorkItemRow.operations_used < WorkItemRow.max_operations,
            ~active_attempt,
        )
        .subquery()
    )
    rows = (
        await db.execute(
            select(ranked.c.item_id, ranked.c.mission_id)
            .where(ranked.c.rank <= per_mission)
            .order_by(ranked.c.created_at, ranked.c.item_id)
        )
    ).all()
    groups: dict[UUID, list[UUID]] = {}
    for item_id, mission_id in rows:
        groups.setdefault(mission_id, []).append(item_id)
    ordered: list[UUID] = []
    while groups and len(ordered) < limit:
        for mission_id in list(groups):
            ordered.append(groups[mission_id].pop(0))
            if not groups[mission_id]:
                del groups[mission_id]
            if len(ordered) >= limit:
                break
    return ordered


async def attempt_history(db: AsyncSession, work_item_id: UUID) -> list[dict[str, Any]]:
    rows = list(
        (
            await db.scalars(
                select(AgentDelegationRow)
                .where(AgentDelegationRow.work_item_id == work_item_id)
                .order_by(AgentDelegationRow.created_at, AgentDelegationRow.id)
            )
        ).all()
    )
    return [
        {
            "delegation_id": str(row.id),
            "inline_attempt": bool(row.authorization_snapshot.get("inline_attempt")),
            "inline_active": row.authorization_snapshot.get("inline_active") is True,
            "host_delegation_id": row.authorization_snapshot.get("main_delegation_id"),
            "state": row.state,
            "parent_run_id": str(row.parent_run_id),
            "a2a_task_id": row.a2a_task_id,
            "context_id": str(row.context_id) if row.context_id else None,
            "result_artifact_id": str(row.result_artifact_id) if row.result_artifact_id else None,
            "diagnostic": row.diagnostic,
            "summary": row.summary[:2000],
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]
