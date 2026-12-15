"""Worker 持久工作原语及同事务的活跃上下文绑定。

独立执行由可靠运行时按槽位与预算启动；明确的内联创建在提交前建立执行归属。
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from agent_workbench.config.settings import Settings
from agent_workbench.contracts.enums import ErrorCode
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.worker_tools import WorkerToolRequest
from agent_workbench.domain import work_items
from agent_workbench.persistence.db import Database
from agent_workbench.persistence.tables import AgentDelegationRow, MissionRow, RunRow, SessionRow

MAX_OBJECTIVE = 4000
MAX_BACKGROUND = 8000


def _uuid(value: Any, field: str) -> UUID:
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        raise ApiError(ErrorCode.VALIDATION_FAILED, f"{field} 不是有效 UUID") from None


async def _mission_for(db: Any, row: AgentDelegationRow, *, lock: bool = False) -> MissionRow:
    if row.mission_id is None:
        raise ApiError(ErrorCode.CONFLICT, "只有长期 Mission 内可以管理正式 Work Item")
    mission = (await work_items._lock_mission(db, row.mission_id) if lock
               else await db.get(MissionRow, row.mission_id))
    if mission is None:
        raise ApiError(ErrorCode.NOT_FOUND, "Mission 不存在")
    if mission.status != "active":
        raise ApiError(ErrorCode.CONFLICT, "Mission 已关闭，不能管理 Work Item")
    return mission


async def _authorized_host(db: Any, settings: Settings, row: AgentDelegationRow) -> tuple[MissionRow, AgentDelegationRow]:
    from agent_workbench.domain.worker_evidence import guard

    mission = await _mission_for(db, row, lock=True)
    current = await db.get(AgentDelegationRow, row.id, with_for_update=True, populate_existing=True)
    parent = await db.get(SessionRow, row.parent_session_id)
    run = await db.get(RunRow, row.parent_run_id)
    guard(parent, run, current, settings, mission)
    assert current is not None
    return mission, current


async def handle(
    db: Database, settings: Settings, row: AgentDelegationRow, value: WorkerToolRequest
) -> dict[str, Any]:
    if value.phase != "step":
        raise ApiError(ErrorCode.VALIDATION_FAILED, "Work Item 回调必须使用 step 阶段")
    action = str(value.arguments.get("action") or "")
    try:
        if action == "create":
            return await _create(db, settings, row, value)
        if action == "claim":
            return await _claim(db, settings, row, value)
        if action == "release":
            return await _release(db, settings, row, value)
        if action == "cancel":
            return await _cancel(db, settings, row, value)
        if action == "activate":
            return await _activate(db, settings, row, value)
        if action == "deactivate":
            return await _deactivate(db, settings, row)
        if action == "finish":
            return await _finish(db, settings, row, value)
        if action in {"list", "get"}:
            return await _read(db, row, value, action)
    except ApiError as exc:
        # 业务拒绝要成为模型可读的结构化结果，而不是把 Worker 通道打成 5xx。
        return {"ok": False, "error": exc.code, "message": exc.message}
    raise ApiError(ErrorCode.VALIDATION_FAILED, "Work Item 动作不受支持")


async def _activate(
    db: Database, settings: Settings, row: AgentDelegationRow, value: WorkerToolRequest
) -> dict[str, Any]:
    from agent_workbench.domain import work_item_inline

    work_item_id = _uuid(value.arguments.get("work_item_id"), "work_item_id")
    async with db.transaction() as session:
        mission, main = await _authorized_host(session, settings, row)
        return await work_item_inline.activate(
            session,
            main=main,
            mission=mission,
            work_item_id=work_item_id,
            settings=settings,
        )


async def _deactivate(db: Database, settings: Settings, row: AgentDelegationRow) -> dict[str, Any]:
    from agent_workbench.domain import work_item_inline

    async with db.transaction() as session:
        _, main = await _authorized_host(session, settings, row)
        return await work_item_inline.deactivate(session, main=main)


async def _finish(
    db: Database, settings: Settings, row: AgentDelegationRow, value: WorkerToolRequest
) -> dict[str, Any]:
    from agent_workbench.domain import work_item_inline

    work_item_id = _uuid(value.arguments.get("work_item_id"), "work_item_id")
    summary = str(value.arguments.get("summary") or "").strip()
    if not summary or len(summary) > 4000:
        raise ApiError(ErrorCode.VALIDATION_FAILED, "finish 需要一句可读的结果说明")
    async with db.transaction() as session:
        _, main = await _authorized_host(session, settings, row)
        return await work_item_inline.finish(
            session,
            main=main,
            work_item_id=work_item_id,
            summary=summary,
            settings=settings,
        )


async def _create(
    db: Database, settings: Settings, row: AgentDelegationRow, value: WorkerToolRequest
) -> dict[str, Any]:
    args = value.arguments
    start_inline = args.get("start_inline", False)
    if not isinstance(start_inline, bool):
        raise ApiError(ErrorCode.VALIDATION_FAILED, "start_inline 必须为布尔值")
    objective = str(args.get("objective") or "").strip()
    background = str(args.get("background") or "")[:MAX_BACKGROUND]
    if not objective or len(objective) > MAX_OBJECTIVE:
        raise ApiError(ErrorCode.VALIDATION_FAILED, "Work Item 目标缺失或过长")
    refs = args.get("evidence_refs") or []
    if not isinstance(refs, list) or len(refs) > 16:
        raise ApiError(ErrorCode.VALIDATION_FAILED, "evidence_refs 必须是至多 16 项的列表")
    requested = args.get("max_operations")
    max_operations = settings.work_item_max_operations
    if requested is not None:
        try:
            max_operations = min(settings.work_item_max_operations, max(1, int(requested)))
        except (TypeError, ValueError):
            raise ApiError(ErrorCode.VALIDATION_FAILED, "max_operations 必须是整数") from None
    # 同一 ToolCall 的重试必须落在同一个 Work Item 上；Worker 不必自己发明幂等键。
    key = str(args.get("idempotency_key") or f"worker:{row.id}:{value.tool_call_id}")[:160]
    async with db.transaction() as session:
        mission, delegation = await _authorized_host(session, settings, row)
        item, created = await work_items.create(
            session,
            mission_id=mission.id,
            origin_delegation_id=delegation.id,
            objective=objective,
            background=background,
            evidence_refs=[_uuid(ref, "evidence_refs") for ref in refs],
            idempotency_key=key,
            source_work_item_id=(
                _uuid(args["source_work_item_id"], "source_work_item_id")
                if args.get("source_work_item_id")
                else None
            ),
            max_operations=max_operations,
            max_attempts=settings.work_item_max_attempts,
            notify_main_on_completion=bool(args.get("notify_main_on_completion")),
            reuse_source_context=bool(args.get("reuse_source_context")),
            claim_now=bool(args.get("claim", True)),
            claim_lease_seconds=settings.work_item_claim_seconds,
            start_inline=start_inline,
        )
        if start_inline:
            from agent_workbench.domain import work_item_inline

            # 创建与绑定共同提交。失败会回滚新工作和额度分配。
            # 已完成或已切走的创建回执重放，不重新激活旧工作。
            if created or await work_item_inline.find_active(session, delegation, item.id) is not None:
                activation = await work_item_inline.activate(
                    session, main=delegation, mission=mission,
                    work_item_id=item.id, settings=settings,
                )
                return {**activation, "created": created}
        return {"ok": True, "created": created, "work_item": work_items.projection(item)}


async def _claim(
    db: Database, settings: Settings, row: AgentDelegationRow, value: WorkerToolRequest
) -> dict[str, Any]:
    work_item_id = _uuid(value.arguments.get("work_item_id"), "work_item_id")
    async with db.transaction() as session:
        _, delegation = await _authorized_host(session, settings, row)
        item = await work_items.claim(
            session,
            work_item_id=work_item_id,
            delegation_id=delegation.id,
            lease_seconds=settings.work_item_claim_seconds,
        )
        return {"ok": True, "work_item": work_items.projection(item)}


async def _release(
    db: Database, settings: Settings, row: AgentDelegationRow, value: WorkerToolRequest
) -> dict[str, Any]:
    work_item_id = _uuid(value.arguments.get("work_item_id"), "work_item_id")
    async with db.transaction() as session:
        _, delegation = await _authorized_host(session, settings, row)
        item = await work_items.release(
            session, work_item_id=work_item_id, delegation_id=delegation.id
        )
        return {"ok": True, "work_item": work_items.projection(item)}


async def _cancel(
    db: Database, settings: Settings, row: AgentDelegationRow, value: WorkerToolRequest
) -> dict[str, Any]:
    work_item_id = _uuid(value.arguments.get("work_item_id"), "work_item_id")
    async with db.transaction() as session:
        _, delegation = await _authorized_host(session, settings, row)
        item = await work_items.cancel(
            session, work_item_id=work_item_id, delegation_id=delegation.id
        )
        return {"ok": True, "work_item": work_items.projection(item)}


async def _read(
    db: Database, row: AgentDelegationRow, value: WorkerToolRequest, action: str
) -> dict[str, Any]:
    async with db.transaction() as session:
        delegation = await session.get(AgentDelegationRow, row.id)
        if delegation is None:
            raise ApiError(ErrorCode.NOT_FOUND, "委派不存在")
        mission = await session.get(MissionRow, delegation.mission_id) if delegation.mission_id else None
        if mission is None:
            raise ApiError(ErrorCode.CONFLICT, "只有长期 Mission 内可以读取正式 Work Item")
        if action == "get":
            item = await work_items.read(session, _uuid(value.arguments.get("work_item_id"), "work_item_id"))
            if item.mission_id != mission.id:
                raise ApiError(ErrorCode.NOT_FOUND, "Work Item 不属于该 Mission")
            return {
                "ok": True,
                "work_item": work_items.projection(item),
                "attempts": await work_items.attempt_history(session, item.id),
            }
        states = value.arguments.get("states")
        if states is not None and (not isinstance(states, list) or any(not isinstance(s, str) for s in states)):
            raise ApiError(ErrorCode.VALIDATION_FAILED, "states 必须是字符串列表")
        items = await work_items.list_for_mission(
            session, mission.id, states=states, limit=20
        )
        return {"ok": True, "work_items": [work_items.projection(item) for item in items]}
