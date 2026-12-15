"""A bounded read projection; all state continues to belong to existing records."""

from typing import Any

from pydantic import BaseModel, Field


class MissionChanges(BaseModel):
    mission_id: str
    status: str
    main_state: str
    previous_decision: dict[str, Any]
    workers_by_state: dict[str, int]
    work_by_state: dict[str, int]
    pending_important_events: int
    recent_shared_observations: list[dict[str, Any]] = Field(default_factory=list)
    note: str
