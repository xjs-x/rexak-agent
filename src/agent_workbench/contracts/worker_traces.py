"""Bounded process queries shared by Main, Worker and the console."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

TRACE_TOOLS = ["list_worker_traces", "search_worker_traces", "get_worker_trace"]


class TraceQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["list", "search", "get"] = "list"
    query: str = Field(default="", max_length=128)
    delegation_id: UUID | None = None
    work_item_id: UUID | None = None
    cursor: str | None = Field(default=None, max_length=2048)
    limit: int = Field(default=10, ge=1, le=20)
    step_refs: list[str] = Field(default_factory=list, max_length=5)
    include_detail: bool = False
    search_artifacts: bool = True


class TracePage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[dict] = Field(default_factory=list)
    next_cursor: str | None = None
    has_more: bool = False
    search_scope: str
    coverage: dict = Field(default_factory=dict)
