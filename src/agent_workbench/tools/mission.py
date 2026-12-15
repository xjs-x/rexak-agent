"""Main 对长期 Mission 的显式决定；不是完成证明或固定规划器。"""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from langchain.tools import ToolRuntime
from langchain_core.tools import tool

from agent_workbench.agent.context import RunContext
from agent_workbench.contracts.enums import OperationStatus
from agent_workbench.contracts.tool import ToolResult
from agent_workbench.domain.missions import decide, mission_projection
from agent_workbench.persistence.tables import RunRow


@tool
async def set_mission_state(
    runtime: ToolRuntime[RunContext],
    action: Literal["sleep", "continue", "complete"],
    reason: str = "",
    review_in_seconds: float | None = None,
) -> ToolResult:
    """记录 Main 对长期目标的判断。

    sleep 表示本轮让出模型资源而非目标完成，可选下一次主动回顾秒数；
    成功提交sleep后，当前工具批次结算即结束本轮，无需再发最终回答；Worker继续独立工作。
    continue 表示本轮继续亲自推进；complete 只能由 Main 判断用户最终目标已达成后调用。
    普通自然文本结束不会自动完成 Mission。
    """
    toolbox = runtime.context.toolbox
    if action != "sleep" and review_in_seconds is not None:
        raise ValueError("只有 sleep 可以安排下一次主动回顾")
    if review_in_seconds is not None and not 0 < review_in_seconds <= 31_536_000:
        raise ValueError("review_in_seconds 必须在 0 到一年之间")
    async with toolbox.db.transaction() as db:
        run = await db.get(RunRow, toolbox.run_id)
        if run is None:
            raise ValueError("当前 Main Run 不存在")
        tool_call_id = runtime.tool_call_id or "missing-mission-tool-call"
        if tool_call_id == "missing-mission-tool-call":
            raise ValueError("Mission 决定必须来自一次可追踪的 ToolCall")
        mission = await decide(
            db,
            run=run,
            action=action,
            reason=reason,
            decision_ref=tool_call_id,
            review_in_seconds=review_in_seconds,
        )
    projection = mission_projection(mission)
    assert projection is not None
    return ToolResult(
        operation_id=UUID(int=0),
        status=OperationStatus.SUCCEEDED,
        summary=(
            "Mission 完成决定已记录；本 Run 收尾归档后落定为终态，剩余 Worker 进入取消结算。"
            if action == "complete"
            else "Main 将休眠，Mission 保持开放。"
            if action == "sleep"
            else "Mission 保持开放，Main 本轮继续推进。"
        ),
        data=projection,
    )


@tool
async def get_mission_changes(runtime: ToolRuntime[RunContext]) -> str:
    """按需读取全局变化：上次决策、Worker/工作状态及近期假设/反证来源。状态完成不等于目标满足。"""
    import json

    from agent_workbench.domain.mission_changes import mission_changes
    from agent_workbench.persistence.tables import MissionRow, RunRow, SessionRow

    box = runtime.context.toolbox
    async with box.db.session() as db:
        parent, run = await db.get(SessionRow, box.session_id), await db.get(RunRow, box.run_id)
        if not parent or parent.owner_id != box.settings.owner_id or parent.status == "deleted" or not run or run.session_id != parent.id:
            raise ValueError("mission_scope_unavailable")
        mission = await db.get(MissionRow, run.mission_id) if run.mission_id else None
        if mission is None:
            return json.dumps({"status": "legacy_run_without_mission"})
        return json.dumps(await mission_changes(db, mission), ensure_ascii=False)


__all__ = ["get_mission_changes", "set_mission_state"]
