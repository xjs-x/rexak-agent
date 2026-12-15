"""Internal Pi Operations callback. Model-facing schemas remain the official Pi schemas."""

from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WorkerToolRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: str = Field(min_length=1, max_length=128)
    worker_id: UUID
    context_id: UUID
    tool_call_id: str = Field(min_length=1, max_length=256)
    tool: Literal["read", "write", "edit", "bash", "grep", "find", "skill_script", "work_item"]
    phase: Literal["begin", "step", "poll", "finish", "settle"]
    arguments: dict[str, Any] = Field(default_factory=dict)
    step: int = Field(default=0, ge=0, le=128)
    operation_id: UUID | None = None
    result: dict[str, Any] | None = None
    #: 当前活跃 Work Item（同一 Worker 顺序执行多个任务时用于操作归属）。
    work_item_id: UUID | None = None
