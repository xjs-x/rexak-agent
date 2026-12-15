"""Console process search delegates to the same bounded projection as agents."""

from uuid import UUID

from fastapi import APIRouter, Request

from agent_workbench.api.auth import LocalAuth
from agent_workbench.config.settings import get_settings
from agent_workbench.contracts.enums import ErrorCode
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.mission_changes import MissionChanges
from agent_workbench.contracts.worker_traces import TracePage, TraceQuery
from agent_workbench.domain.mission_changes import mission_changes
from agent_workbench.domain.worker_traces import TraceScope, query_traces
from agent_workbench.persistence.db import get_database
from agent_workbench.persistence.tables import MissionRow, RunRow, SessionRow

router = APIRouter(prefix="/api", tags=["ultra"])


@router.get("/sessions/{session_id}/runs/{run_id}/mission-changes", response_model=MissionChanges)
async def read_mission_changes(session_id: UUID, run_id: UUID, request: Request) -> dict:
    settings = get_settings()
    auth = LocalAuth(settings)
    auth.check_origin(request)
    auth.require_session(request)
    async with get_database().session() as db:
        session, run = await db.get(SessionRow, session_id), await db.get(RunRow, run_id)
        if not session or session.owner_id != settings.owner_id or session.status == "deleted" or not run or run.session_id != session_id:
            raise ApiError(ErrorCode.NOT_FOUND, "任务不存在")
        mission = await db.get(MissionRow, run.mission_id) if run.mission_id else None
        if mission is None:
            raise ApiError(ErrorCode.NOT_FOUND, "此历史运行没有 Mission")
        return await mission_changes(db, mission)


@router.post("/sessions/{session_id}/runs/{run_id}/worker-traces", response_model=TracePage)
async def worker_traces(session_id: UUID, run_id: UUID, query: TraceQuery, request: Request) -> TracePage:
    settings = get_settings()
    auth = LocalAuth(settings)
    auth.check_origin(request)
    auth.require_session(request)
    async with get_database().session() as db:
        session = await db.get(SessionRow, session_id)
        run = await db.get(RunRow, run_id)
        if not session or session.owner_id != settings.owner_id or session.status == "deleted" or not run or run.session_id != session_id:
            raise ApiError(ErrorCode.NOT_FOUND, "任务不存在")
        try:
            return await query_traces(db, settings, TraceScope(session_id, run.mission_id, run_id), query)
        except ValueError as exc:
            raise ApiError(ErrorCode.VALIDATION_FAILED, str(exc)) from exc
