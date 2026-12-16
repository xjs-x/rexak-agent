"""Mission 生命周期、持久唤醒和 Main 恢复调度。

Mission 只拥有长期目标与全局决定；图消息仍归 checkpoint，执行回执仍归既有台账。
本模块不评分事件，也不替模型判断用户目标是否完成。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid5

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from agent_workbench.contracts.delegation import TERMINAL_DELEGATIONS
from agent_workbench.contracts.enums import ACTIVE_RUN_STATUSES, RunStatus
from agent_workbench.observability.events import EventType, append_event
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ExecutionWaitSetRow,
    MissionEventRow,
    MissionRow,
    RunRow,
    SessionRow,
)

MISSION_ACTIVE = "active"
MISSION_PAUSED = "paused"
MISSION_CANCELLING = "cancelling"
MISSION_CANCELLED = "cancelled"
#: 已作出完成决定、仍由决策 Run 收尾的短窗口。它不是开放状态：
#: 新 Worker、新事件和新外部操作都不得再取得该 Mission 的授权。
MISSION_COMPLETING = "completing"
MISSION_COMPLETED = "completed"
MISSION_OPEN_STATES = {MISSION_ACTIVE}

#: 存在后台 Worker/WorkItem 但全部静止后最多自动复核 1 次；纯单轮空结束或超限后直接进入 needs_user。
IDLE_REVIEW_LIMIT = 1
#: 无工作回顾的退避间隔（秒），保留供显式多轮策略使用；不构成高频轮询。
IDLE_REVIEW_DELAYS = (60.0,)


def completion_decision_owned_by(mission: MissionRow | None, run_id: UUID) -> bool:
    """该 Run 是否就是作出完成决定、仍需收尾归档的那次 Main Run。"""
    return bool(
        mission is not None
        and mission.status in {MISSION_COMPLETING, MISSION_COMPLETED}
        and mission.decision_run_id == run_id
    )


def sleep_decision_owned_by(mission: MissionRow, run_id: UUID) -> bool:
    """The deciding Run must yield before ordinary events can wake its successor."""
    return bool(mission.status == MISSION_ACTIVE and mission.main_state == "sleeping"
                and mission.decision_run_id == run_id and mission.decision_ref)


def mission_message_id(event_id: UUID) -> str:
    return f"mission-event:{event_id}"


async def create_for_run(
    db: AsyncSession, run: RunRow, objective: str, *, operations_budget: int | None = None
) -> MissionRow:
    mission = MissionRow(
        session_id=run.session_id,
        objective=objective,
        status=MISSION_ACTIVE,
        main_state="queued",
        operations_budget=operations_budget,
        execution_run_id=run.id,
        execution_owner_generation=max(1, int(run.owner_generation or 0)),
        execution_control_version=int(run.control_version or 0),
    )
    db.add(mission)
    await db.flush()
    run.mission_id = mission.id
    await db.flush()
    return mission


async def attach_for_new_run(
    db: AsyncSession, run: RunRow, objective: str, *, operations_budget: int | None = None
) -> MissionRow:
    """继续最近仍开放的 Mission；已终结目标的新输入建立新 Mission。"""
    previous = (
        await db.execute(
            select(RunRow)
            .where(RunRow.session_id == run.session_id, RunRow.id != run.id, RunRow.mission_id.is_not(None))
            .order_by(RunRow.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if previous is not None:
        mission = await db.get(MissionRow, previous.mission_id)
        if mission is not None and mission.status == MISSION_ACTIVE:
            run.mission_id = mission.id
            mission.main_state = "queued"
            mission.idle_signature = None
            mission.idle_rounds = 0
            await db.flush()
            return mission
    return await create_for_run(db, run, objective, operations_budget=operations_budget)


async def for_run(db: AsyncSession, run_id: UUID) -> MissionRow | None:
    mission_id = await db.scalar(select(RunRow.mission_id).where(RunRow.id == run_id))
    return await db.get(MissionRow, mission_id) if mission_id is not None else None


def execution_fields(mission: MissionRow | None) -> dict[str, Any]:
    if mission is None or mission.execution_run_id is None:
        return {}
    return {
        "execution_run_id": mission.execution_run_id,
        "execution_owner": f"mission-{mission.id}",
        "execution_owner_generation": mission.execution_owner_generation,
        "execution_control_version": mission.execution_control_version,
    }


async def record_event(
    db: AsyncSession,
    mission: MissionRow,
    *,
    kind: str,
    payload: dict[str, Any],
    event_id: UUID | None = None,
    source_delegation_id: UUID | None = None,
    available_at: datetime | None = None,
) -> MissionEventRow:
    """按稳定身份幂等登记事件。调用方负责把长正文留在 Artifact。"""
    ident = event_id or uuid5(mission.id, f"{kind}:{sha256(str(payload).encode()).hexdigest()}")
    existing = await db.get(MissionEventRow, ident)
    if existing is not None:
        return existing
    row = MissionEventRow(
        id=ident,
        mission_id=mission.id,
        session_id=mission.session_id,
        kind=kind,
        source_delegation_id=source_delegation_id,
        payload={**payload, "event_id": str(ident)},
        available_at=available_at or datetime.now(UTC),
    )
    db.add(row)
    await db.flush()
    return row


async def record_worker_terminal(
    db: AsyncSession, delegation: AgentDelegationRow, remote_state: str
) -> MissionEventRow | None:
    """Worker 终态默认只进入持久记录，不逐个消耗 Main 的模型上下文。

    例外只有两类：Main 直接委派的 Worker **明确失败**（需要全局处置），
    以及全部工作同时静止后的空闲复核（见 `_schedule_idle_review`）。
    Work Item 执行尝试的结果由 `settle_for_attempt` 记录，不走这里。
    """
    if delegation.mission_id is None or remote_state not in TERMINAL_DELEGATIONS:
        return None
    mission = await db.get(MissionRow, delegation.mission_id)
    if mission is None or mission.status != MISSION_ACTIVE:
        # 已关闭/暂停的 Mission 不再产生无人可消费的唤醒事件。
        return None
    if delegation.work_item_id is not None or remote_state in {"completed", "cancelled"}:
        # 普通完成/取消是持久事实，不是唤醒理由；Main 需要时自行查询。
        await _schedule_idle_review(db, mission, delegation.parent_run_id)
        return None
    return await record_event(
        db,
        mission,
        kind="worker_blocked",
        event_id=uuid5(delegation.id, f"terminal:{remote_state}"),
        source_delegation_id=delegation.id,
        payload={
            "delegation_id": str(delegation.id),
            "parent_run_id": str(delegation.parent_run_id),
            "worker_state": remote_state,
            "summary": delegation.summary[:4000],
            "result_artifact_id": str(delegation.result_artifact_id) if delegation.result_artifact_id else None,
            "context_id": str(delegation.context_id) if delegation.context_id else None,
            "a2a_task_id": delegation.a2a_task_id,
        },
    )


async def decide(
    db: AsyncSession,
    *,
    run: RunRow,
    action: str,
    reason: str,
    decision_ref: str,
    review_in_seconds: float | None = None,
) -> MissionRow:
    mission = await for_run(db, run.id)
    if mission is None:
        raise ValueError("当前 Run 不属于 Mission")
    await db.execute(select(SessionRow).where(SessionRow.id == mission.session_id).with_for_update())
    locked = await db.scalar(select(MissionRow).where(MissionRow.id == mission.id).with_for_update())
    assert locked is not None
    if locked.status != MISSION_ACTIVE or run.status != str(RunStatus.RUNNING):
        raise ValueError("Mission 或 Main Run 当前不接受全局决定")
    now = datetime.now(UTC)
    locked.decision_run_id = run.id
    locked.decision_ref = decision_ref
    locked.decision_reason = reason[:4000]
    locked.revision += 1
    if action == "complete":
        # 先进入 completing：立即关闭新授权，但把"本 Run 的收尾模型轮次与归档"
        # 留给发起决定的同一个 Run。终态 only 由该 Run 结算时落定。
        locked.status = MISSION_COMPLETING
        locked.main_state = "completing"
        locked.next_review_at = None
        locked.execution_control_version += 1
        await request_mission_workers_cancel(db, locked)
    elif action == "sleep":
        locked.main_state = "sleeping"
        locked.next_review_at = (
            now + timedelta(seconds=review_in_seconds) if review_in_seconds is not None else None
        )
    elif action == "continue":
        locked.main_state = "running"
        locked.next_review_at = None
    else:
        raise ValueError("未知 Mission 决定")
    await db.flush()
    return locked


async def settle_completion(db: AsyncSession, run: RunRow) -> MissionRow | None:
    """把该 Run 作出的完成决定落定为 Mission 终态。可重复调用。"""
    mission = await for_run(db, run.id)
    if mission is None:
        return None
    if mission.status != MISSION_COMPLETING or mission.decision_run_id != run.id:
        return mission
    mission.status = MISSION_COMPLETED
    mission.completed_at = mission.completed_at or datetime.now(UTC)
    if mission.main_state == "completing":
        mission.main_state = "completed"
    await db.flush()
    return mission


async def request_mission_workers_cancel(db: AsyncSession, mission: MissionRow) -> None:
    result = await db.execute(
        select(AgentDelegationRow)
        .where(AgentDelegationRow.mission_id == mission.id)
        .with_for_update()
    )
    rows = result.scalars().all()
    for row in rows:
        if row.state not in TERMINAL_DELEGATIONS:
            row.cancel_requested = True
            row.state = "cancel_requested"
            row.updated_at = datetime.now(UTC)


async def synchronize_run_state(
    db: AsyncSession,
    run: RunRow,
    target: RunStatus,
    *,
    response_message_id: str | None = None,
) -> MissionRow | None:
    mission = await for_run(db, run.id)
    if mission is None:
        return None
    locked = await db.scalar(select(MissionRow).where(MissionRow.id == mission.id).with_for_update())
    assert locked is not None
    if target == RunStatus.COMPLETED:
        if locked.status in {MISSION_COMPLETED, MISSION_COMPLETING}:
            # completing 只有在决策 Run 自己结算时才落定为终态（见 settle_completion）。
            locked.main_state = "completed" if locked.status == MISSION_COMPLETED else "completing"
        else:
            locked.main_state = "sleeping"
            if locked.decision_run_id != run.id:
                locked.decision_run_id = run.id
                locked.decision_ref = response_message_id or f"model-finished:{run.id}"
                locked.decision_reason = "本轮 Main 自然结束；未作出 Mission 完成决定。"
                locked.revision += 1
            await _schedule_idle_review(db, locked, run.id)
    elif target == RunStatus.WAITING_TOOL:
        locked.main_state = "waiting_tool"
    elif target == RunStatus.WAITING_USER:
        locked.main_state = "waiting_user"
    elif target == RunStatus.PAUSED:
        locked.status = MISSION_PAUSED
        locked.main_state = "paused"
        locked.next_review_at = None
    elif target == RunStatus.CANCELLED:
        locked.status = MISSION_CANCELLED
        locked.main_state = "cancelled"
        locked.next_review_at = None
        locked.completed_at = locked.completed_at or datetime.now(UTC)
    elif target == RunStatus.FAILED:
        locked.main_state = "attention_required"
        locked.next_review_at = None
    await db.flush()
    return locked


async def _schedule_idle_review(db: AsyncSession, mission: MissionRow, run_id: UUID) -> None:
    """无有效工作时给出**有界、可恢复**的后续调度，而不是一次事件后永久静默。

    同一份无工作证据只立即唤醒一次；之后按轮次退避安排主动回顾。
    轮次用尽后显式进入 `needs_user`，表示"Mission 仍开放，但没有可自动恢复的
    行动来源，需要用户提供信息或指令"，并写入可见事件。
    """
    if mission.status != MISSION_ACTIVE or mission.next_review_at is not None:
        return
    own_review_pending = await db.scalar(
        select(func.count()).select_from(MissionEventRow).where(
            MissionEventRow.mission_id == mission.id,
            MissionEventRow.kind == "no_work",
            MissionEventRow.delivered_at.is_(None),
        )
    )
    if own_review_pending:
        # 同一次"全部静止"只安排一次即时回顾；重复调用不得推进空闲轮次。
        return
    active_workers = await db.scalar(
        select(func.count()).select_from(AgentDelegationRow).where(
            AgentDelegationRow.mission_id == mission.id,
            AgentDelegationRow.state.not_in(TERMINAL_DELEGATIONS),
        )
    )
    pending_events = await db.scalar(
        select(func.count()).select_from(MissionEventRow).where(
            MissionEventRow.mission_id == mission.id, MissionEventRow.delivered_at.is_(None)
        )
    )
    open_waits = await db.scalar(
        select(func.count()).select_from(ExecutionWaitSetRow).where(
            ExecutionWaitSetRow.run_id.in_(select(RunRow.id).where(RunRow.mission_id == mission.id)),
            ExecutionWaitSetRow.status == "open",
        )
    )
    from agent_workbench.persistence.tables import WorkItemRow

    open_work = list(
        (
            await db.scalars(
                select(WorkItemRow).where(
                    WorkItemRow.mission_id == mission.id,
                    WorkItemRow.state.in_(["queued", "claimed", "running"]),
                )
            )
        ).all()
    )

    def blocked(item: WorkItemRow) -> bool:
        # 登记存在 ≠ 现在可启动：额度/操作上限/尝试上限用尽的记录需要
        # Main 或用户做资源或方向决策，不能让它把 Mission 永久压成"有工作"。
        return (
            item.budget_state == "exhausted"
            or int(item.operations_used) >= int(item.max_operations)
            or int(item.attempt_count) >= int(item.max_attempts)
        )

    blocked_work = [item for item in open_work if blocked(item)]
    actionable_work = [item for item in open_work if not blocked(item)]
    open_work_items = len(open_work)
    exhausted = len(blocked_work)
    startable = [
        item
        for item in actionable_work
        if item.state in {"queued", "claimed"}
    ]
    waiting_slot = [
        item
        for item in actionable_work
        if item.state == "running"
    ]
    if active_workers or pending_events or open_waits or actionable_work:
        # 仍有可执行工作、运行中的工作或待交付事件：这不是空闲。
        # 排队工作等的是执行资源，不是 Main 的判断，不因此唤醒它。
        mission.idle_rounds = 0
        if mission.main_state in {"needs_user", "sleeping"} and actionable_work:
            mission.main_state = "work_pending"
        return
    evidence_count = await db.scalar(
        select(func.count()).select_from(MissionEventRow).where(
            MissionEventRow.mission_id == mission.id,
            # 主动回顾与无工作证据都不是新工作：否则每轮回顾都会重置空闲计数。
            MissionEventRow.kind.not_in(["no_work", "review_due"]),
        )
    )
    signature = sha256(f"no-open-work:{evidence_count or 0}".encode()).hexdigest()
    if mission.idle_signature != signature:
        mission.idle_signature = signature
        mission.idle_rounds = 0
    total_workers = await db.scalar(
        select(func.count()).select_from(AgentDelegationRow).where(
            AgentDelegationRow.mission_id == mission.id,
        )
    )
    had_async_work = bool(total_workers or open_work_items)
    rounds = int(mission.idle_rounds or 0)
    if rounds >= IDLE_REVIEW_LIMIT or (rounds == 0 and not had_async_work):
        # 纯无后台工作的自然结束或复核轮次用尽：不再制造自唤醒，直接进入 needs_user。
        mission.main_state = "needs_user"
        mission.next_review_at = None
        await append_event(
            db,
            session_id=mission.session_id,
            run_id=run_id,
            event_type=EventType.RUN_STATUS,
            payload={
                "scope": "mission",
                "mission_id": str(mission.id),
                "status": mission.status,
                "main_state": "needs_user",
                "reason": "no_automatic_resume_source",
                "idle_rounds": rounds,
                "open_work_items": open_work_items,
                "budget_exhausted_items": exhausted,
                "blocked_work_items": exhausted,
                "startable_work_items": len(startable),
                "waiting_resource_items": len(waiting_slot),
                "note": (
                    "程序已没有可自动恢复的行动来源。这不是\"探索不值得继续\"的结论；"
                    "是否继续、调整方向或补充资源由 Main 与用户决定。"
                ),
            },
        )
        return
    mission.idle_rounds = rounds + 1
    if rounds == 0:
        await record_event(
            db,
            mission,
            kind="no_work",
            event_id=uuid5(mission.id, f"no-work:{signature}"),
            payload={
                "reason": "no_executable_work_or_wait",
                "evidence_count": evidence_count or 0,
                "blocked_work_items": exhausted,
                "startable_work_items": len(startable),
                "waiting_resource_items": len(waiting_slot),
                "note": "所有已知工作同时静止或缺少可启动资源；普通任务结果可能尚未阅读，可用 list_work_items 查看。",
            },
        )
        mission.main_state = "sleeping"
        return
    delay = IDLE_REVIEW_DELAYS[min(rounds - 1, len(IDLE_REVIEW_DELAYS) - 1)]
    mission.next_review_at = datetime.now(UTC) + timedelta(seconds=delay)
    mission.main_state = "sleeping"


async def claim_for_running_run(
    db: AsyncSession, run: RunRow, already_in_checkpoint: set[str]
) -> list[MissionEventRow]:
    if run.status != str(RunStatus.RUNNING) or run.mission_id is None:
        return []
    mission = await db.scalar(select(MissionRow).where(MissionRow.id == run.mission_id).with_for_update())
    if mission is None or mission.status != MISSION_ACTIVE or sleep_decision_owned_by(mission, run.id):
        return []
    now = datetime.now(UTC)
    checkpoint_ids = []
    for value in already_in_checkpoint:
        try:
            checkpoint_ids.append(UUID(value))
        except (ValueError, TypeError):
            continue
    result = await db.execute(
        select(MissionEventRow)
        .where(
            MissionEventRow.mission_id == mission.id,
            MissionEventRow.delivered_at.is_(None),
            MissionEventRow.available_at <= now,
            MissionEventRow.id.not_in(checkpoint_ids),
        )
        .order_by(MissionEventRow.created_at, MissionEventRow.id)
        .limit(16)
        .with_for_update()
    )
    rows = list(result.scalars().all())
    for row in rows:
        row.claimed_run_id = run.id
    await db.flush()
    return rows


async def confirm_checkpoint_deliveries(
    db: AsyncSession, run: RunRow, delivered_ids: set[str]
) -> None:
    """仅在图状态已提交后调用；数据库回执不是交付证明。"""
    if run.mission_id is None or not delivered_ids:
        return
    now = datetime.now(UTC)
    for value in delivered_ids:
        try:
            ident = UUID(value)
        except (ValueError, TypeError):
            continue
        await db.execute(
            update(MissionEventRow)
            .where(
                MissionEventRow.id == ident,
                MissionEventRow.mission_id == run.mission_id,
                MissionEventRow.claimed_run_id == run.id,
                MissionEventRow.delivered_at.is_(None),
            )
            .values(
                delivered_at=now,
                delivery_run_id=run.id,
                delivery_message_id=mission_message_id(ident),
            )
        )


async def _due_review(db: AsyncSession, mission: MissionRow, now: datetime) -> None:
    if mission.next_review_at is None or mission.next_review_at > now:
        return
    scheduled = mission.next_review_at.isoformat()
    await record_event(
        db,
        mission,
        kind="review_due",
        event_id=uuid5(mission.id, f"review:{scheduled}"),
        payload={"scheduled_for": scheduled},
        available_at=mission.next_review_at,
    )


async def dispatch_due_missions(db: Any, *, limit: int = 64) -> list[UUID]:
    """确定性地投递事件；Session 锁 + 部分唯一索引保证最多一个 Main Run。"""
    now = datetime.now(UTC)
    async with db.session() as session:
        candidates = (
            (
                await session.execute(
                    select(MissionRow.id)
                    .where(
                        MissionRow.status == MISSION_ACTIVE,
                        (
                            (MissionRow.next_review_at.is_not(None) & (MissionRow.next_review_at <= now))
                            | select(MissionEventRow.id)
                            .where(
                                MissionEventRow.mission_id == MissionRow.id,
                                MissionEventRow.delivered_at.is_(None),
                                MissionEventRow.available_at <= now,
                            )
                            .exists()
                        ),
                    )
                    .order_by(MissionRow.created_at)
                    .limit(limit)
                )
            )
            .scalars()
            .all()
        )
    awakened: list[UUID] = []
    for mission_id in candidates:
        async with db.transaction() as session:
            parent = await session.scalar(
                select(SessionRow).where(
                    SessionRow.id == select(MissionRow.session_id).where(MissionRow.id == mission_id).scalar_subquery()
                ).with_for_update()
            )
            mission = await session.scalar(
                select(MissionRow).where(MissionRow.id == mission_id).with_for_update()
            )
            if parent is None or mission is None or mission.status != MISSION_ACTIVE:
                continue
            await _due_review(session, mission, datetime.now(UTC))
            result = await session.execute(
                select(MissionEventRow)
                .where(
                    MissionEventRow.mission_id == mission.id,
                    MissionEventRow.delivered_at.is_(None),
                    MissionEventRow.available_at <= datetime.now(UTC),
                )
                .order_by(MissionEventRow.created_at, MissionEventRow.id)
                .with_for_update()
            )
            events = list(result.scalars().all())
            if not events:
                continue
            active = await session.scalar(
                select(RunRow)
                .where(RunRow.session_id == mission.session_id, RunRow.status.in_(ACTIVE_RUN_STATUSES))
                .with_for_update()
            )
            if any(event.kind == "review_due" for event in events):
                mission.next_review_at = None
            if active is not None:
                if sleep_decision_owned_by(mission, active.id):
                    continue
                if active.status in {
                    str(RunStatus.QUEUED),
                    str(RunStatus.RUNNING),
                    str(RunStatus.WAITING_TOOL),
                    str(RunStatus.WAITING_USER),
                }:
                    if active.status in {str(RunStatus.WAITING_TOOL), str(RunStatus.WAITING_USER)}:
                        active.status = str(RunStatus.QUEUED)
                    for event in events:
                        event.claimed_run_id = active.id
                    mission.main_state = "queued" if active.status == str(RunStatus.QUEUED) else "running"
                    if active.id not in awakened:
                        awakened.append(active.id)
                continue
            latest = await session.scalar(
                select(RunRow)
                .where(RunRow.mission_id == mission.id)
                .order_by(RunRow.created_at.desc())
                .limit(1)
            )
            if latest is None:
                continue
            config = dict(latest.config_snapshot or {})
            config.pop("restart_checkpoint_on_input", None)
            config["created_from"] = "mission_event"
            config["mission_trigger_event_ids"] = [str(event.id) for event in events]
            from agent_workbench.domain.run_state import create_run

            run = await create_run(
                session,
                session_id=mission.session_id,
                objective=mission.objective,
                provider_id=latest.provider_id or parent.provider_id or "",
                model_name=latest.model_name or parent.model_name or "",
                config_snapshot=config,
                resumed_from_run_id=latest.id,
            )
            run.mission_id = mission.id
            for event in events:
                event.claimed_run_id = run.id
            mission.main_state = "queued"
            await append_event(
                session,
                session_id=mission.session_id,
                run_id=run.id,
                event_type=EventType.RUN_STATUS,
                payload={
                    "status": str(RunStatus.QUEUED),
                    "created_from": "mission_event",
                    "mission_id": str(mission.id),
                    "event_ids": [str(event.id) for event in events],
                },
            )
            awakened.append(run.id)
    return awakened


def mission_projection(mission: MissionRow | None) -> dict[str, Any] | None:
    if mission is None:
        return None
    return {
        "id": str(mission.id),
        "objective": mission.objective,
        "status": mission.status,
        "main_state": mission.main_state,
        "decision_run_id": str(mission.decision_run_id) if mission.decision_run_id else None,
        "decision_ref": mission.decision_ref,
        "decision_reason": mission.decision_reason,
        "next_review_at": mission.next_review_at.isoformat() if mission.next_review_at else None,
        "idle_rounds": int(mission.idle_rounds or 0),
        "operations_budget": mission.operations_budget,
        "operations_allocated": int(mission.operations_allocated or 0),
        "operations_used": int(mission.operations_used or 0),
        "revision": mission.revision,
        "execution_run_id": str(mission.execution_run_id) if mission.execution_run_id else None,
        "execution_control_version": mission.execution_control_version,
    }
