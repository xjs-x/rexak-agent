"""Main 的 Work Item 只读查询入口。

Worker 能查的，Main 必须能查；但默认上下文不自动注入每个局部任务的细节。
这里只复用现有 Work Item 领域服务、执行台账与工件元数据，不建立第二套状态。
"""

from __future__ import annotations

import json
from typing import Any
from uuid import UUID

from langchain.tools import ToolRuntime
from langchain_core.tools import tool
from sqlalchemy import func, select

from agent_workbench.agent.context import RunContext
from agent_workbench.domain import work_items as work_item_domain
from agent_workbench.domain.missions import for_run
from agent_workbench.persistence.tables import ArtifactRow, ToolOperationRow, WorkItemRow

MAX_ATTEMPTS = 5
MAX_ARTIFACTS = 20


async def _current_mission(box: Any) -> Any:
    async with box.db.session() as db:
        return await for_run(db, box.run_id)


@tool
async def list_work_items(
    runtime: ToolRuntime[RunContext],
    states: list[str] | None = None,
    limit: int = 20,
) -> str:
    """查看当前 Mission 的共享工作概况：有哪些正式任务、谁提出、谁在执行、结果是否可信。

    默认不把每个任务的细节注入上下文；用本工具按需查看。states 可过滤
    queued/claimed/running/completed/failed/cancelled/unknown。
    """
    box = runtime.context.toolbox
    if limit < 1 or limit > 50:
        raise ValueError("limit 必须在 1 到 50 之间")
    mission = await _current_mission(box)
    if mission is None:
        return json.dumps({"work_items": [], "note": "当前 Run 不属于长期 Mission"}, ensure_ascii=False)
    async with box.db.session() as db:
        rows = await work_item_domain.list_for_mission(
            db, mission.id, states=states or None, limit=limit
        )
        counts = dict(
            (
                await db.execute(
                    select(WorkItemRow.state, func.count()).where(
                        WorkItemRow.mission_id == mission.id
                    ).group_by(WorkItemRow.state)
                )
            ).all()
        )
    return json.dumps(
        {
            "mission": {
                "id": str(mission.id),
                "status": mission.status,
                "main_state": mission.main_state,
                "operations_budget": mission.operations_budget,
                "operations_allocated": mission.operations_allocated,
                "operations_used": mission.operations_used,
            },
            "counts": {str(key): int(value) for key, value in counts.items()},
            "work_items": [work_item_domain.projection(row) for row in rows],
            "note": "普通任务完成不自动唤醒 Main；需要时用 get_work_item 下钻结果与来源。",
        },
        ensure_ascii=False,
    )


@tool
async def get_work_item(runtime: ToolRuntime[RunContext], work_item_id: str) -> str:
    """按 Work Item ID 获取目标、来源、提出者、认领者、执行尝试、结果工件与相关证据。"""
    box = runtime.context.toolbox
    try:
        identifier = UUID(work_item_id)
    except (TypeError, ValueError):
        raise ValueError("work_item_id 必须是 UUID") from None
    mission = await _current_mission(box)
    if mission is None:
        raise ValueError("当前 Run 不属于长期 Mission")
    async with box.db.session() as db:
        row = await work_item_domain.read(db, identifier)
        if row.mission_id != mission.id:
            raise ValueError("Work Item 不属于当前 Mission")
        attempts = await work_item_domain.attempt_history(db, row.id)
        attempt_ids = [UUID(item["delegation_id"]) for item in attempts]
        operations: list[ToolOperationRow] = []
        artifacts: list[ArtifactRow] = []
        if attempt_ids:
            operations = list(
                (
                    await db.scalars(
                        select(ToolOperationRow)
                        .where(
                            ToolOperationRow.execution_context["agent_delegation_id"].astext.in_(
                                [str(value) for value in attempt_ids]
                            )
                        )
                        .order_by(ToolOperationRow.created_at.desc())
                        .limit(20)
                    )
                ).all()
            )
            if operations:
                artifacts = list(
                    (
                        await db.scalars(
                            select(ArtifactRow)
                            .where(
                                ArtifactRow.source_operation_id.in_(
                                    [operation.operation_id for operation in operations]
                                )
                            )
                            .order_by(ArtifactRow.captured_at.desc())
                            .limit(MAX_ARTIFACTS)
                        )
                    ).all()
                )
        result_artifact = (
            await db.get(ArtifactRow, row.result_artifact_id)
            if row.result_artifact_id is not None
            else None
        )
    projection = work_item_domain.projection(row)
    return json.dumps(
        {
            **projection,
            "attempts": attempts[-MAX_ATTEMPTS:],
            "operations": [
                {
                    "operation_id": str(operation.operation_id),
                    "tool": operation.tool_name,
                    "status": operation.status,
                    "created_at": operation.created_at.isoformat() if operation.created_at else None,
                }
                for operation in operations
            ],
            "result_artifact": (
                {
                    "artifact_id": str(result_artifact.id),
                    "sha256": result_artifact.sha256,
                    "byte_size": result_artifact.byte_size,
                    "media_type": result_artifact.media_type,
                    "summary": result_artifact.summary,
                }
                if result_artifact is not None
                else None
            ),
            "evidence_artifacts": [
                {
                    "artifact_id": str(artifact.id),
                    "sha256": artifact.sha256,
                    "byte_size": artifact.byte_size,
                    "media_type": artifact.media_type,
                    "source_operation_id": (
                        str(artifact.source_operation_id)
                        if artifact.source_operation_id
                        else None
                    ),
                    "summary": artifact.summary,
                }
                for artifact in artifacts
            ],
            "note": "artifact 元数据不是正文；需要时用 read_artifact / search_evidence 读取来源。",
        },
        ensure_ascii=False,
    )


WORK_ITEM_TOOLS = [list_work_items, get_work_item]

__all__ = ["WORK_ITEM_TOOLS", "get_work_item", "list_work_items"]
