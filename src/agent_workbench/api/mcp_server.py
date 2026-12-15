"""An authenticated MCP view of the existing domain; never starts an Agent loop."""

import hmac
import json
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from mcp.server.fastmcp import Context, FastMCP
from sqlalchemy import select
from starlette.responses import JSONResponse

from agent_workbench.config.settings import get_settings
from agent_workbench.domain.mission_changes import mission_changes
from agent_workbench.domain.work_items import list_for_mission, projection
from agent_workbench.domain.worker_evidence import read_view, visible_evidence
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.integrations.mcp import configuration
from agent_workbench.persistence.db import get_database
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    MissionRow,
    RunRow,
    SessionRow,
    ToolOperationRow,
    WorkItemRow,
)


class MCPAccess:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            cfg = get_settings()
            if not configuration(cfg).expose_server:
                return await JSONResponse({"error": "not_found"}, status_code=404)(scope, receive, send)
            token = dict(scope.get("headers", [])).get(b"authorization", b"").decode()
            if not cfg.access_token or cfg.access_token.startswith("change-me") or not hmac.compare_digest(token, "Bearer " + cfg.access_token):
                return await JSONResponse({"error": "unauthorized"}, status_code=401)(scope, receive, send)
        return await self.app(scope, receive, send)


async def owned_mission(db, mission_id: UUID):
    row = await db.scalar(select(MissionRow).join(SessionRow, SessionRow.id == MissionRow.session_id).where(
        MissionRow.id == mission_id, SessionRow.owner_id == get_settings().owner_id, SessionRow.status != "deleted"))
    if row is None:
        raise ValueError("mission_not_found")
    return row


def create_mcp_server():
    server = FastMCP("Rexak Agent", stateless_http=True, json_response=True, streamable_http_path="/")

    @server.tool()
    async def list_missions(cursor: str | None = None, limit: int = 20) -> dict[str, Any]:
        """List owned long-lived missions, preserving stage/goal distinctions."""
        if not 1 <= limit <= 50:
            raise ValueError("invalid_limit")
        async with get_database().session() as db:
            stmt = select(MissionRow).join(SessionRow, SessionRow.id == MissionRow.session_id).where(
                SessionRow.owner_id == get_settings().owner_id, SessionRow.status != "deleted")
            if cursor:
                stmt = stmt.where(MissionRow.id > UUID(cursor))
            rows = list((await db.scalars(stmt.order_by(MissionRow.id).limit(limit+1))).all())
            return {"missions": [{"id": str(r.id), "session_id": str(r.session_id), "objective": r.objective[:1000],
                "status": r.status, "main_state": r.main_state} for r in rows[:limit]],
                "next_cursor": str(rows[limit-1].id) if len(rows) > limit else None}

    @server.tool()
    async def get_mission(mission_id: str) -> dict[str, Any]:
        """Read global progress, last decision and recent candidate observations."""
        async with get_database().session() as db:
            return await mission_changes(db, await owned_mission(db, UUID(mission_id)))

    @server.tool()
    async def list_work_items(mission_id: str, cursor: str | None = None, limit: int = 20) -> dict[str, Any]:
        """Read existing work and result references; completed does not imply verification."""
        if not 1 <= limit <= 50:
            raise ValueError("invalid_limit")
        async with get_database().session() as db:
            mission = await owned_mission(db, UUID(mission_id))
            before = None
            if cursor:
                stamp, ident = cursor.rsplit("|", 1)
                before = (datetime.fromisoformat(stamp), UUID(ident))
            rows = await list_for_mission(db, mission.id, limit=limit+1, before=before)
            return {"work_items": [projection(r) for r in rows[:limit]],
                "next_cursor": f"{rows[limit-1].created_at.isoformat()}|{rows[limit-1].id}" if len(rows) > limit else None}

    @server.tool()
    async def get_work_item(work_item_id: str) -> dict[str, Any]:
        """Read one work item from the authoritative domain model."""
        async with get_database().session() as db:
            row = await db.get(WorkItemRow, UUID(work_item_id))
            if not row:
                raise ValueError("work_item_not_found")
            await owned_mission(db, row.mission_id)
            return projection(row)

    @server.tool()
    async def list_delegations(mission_id: str, cursor: str | None = None, limit: int = 20) -> dict[str, Any]:
        """Read Worker execution states and saved result references."""
        if not 1 <= limit <= 50:
            raise ValueError("invalid_limit")
        async with get_database().session() as db:
            mission = await owned_mission(db, UUID(mission_id))
            stmt = select(AgentDelegationRow).where(AgentDelegationRow.mission_id == mission.id)
            if cursor:
                stmt = stmt.where(AgentDelegationRow.id > UUID(cursor))
            rows = list((await db.scalars(stmt.order_by(AgentDelegationRow.id).limit(limit+1))).all())
            return {"delegations": [{"id": str(r.id), "state": r.state, "objective": r.objective[:1000],
                "work_item_id": str(r.work_item_id) if r.work_item_id else None,
                "result_artifact_id": str(r.result_artifact_id) if r.result_artifact_id else None} for r in rows[:limit]],
                "next_cursor": str(rows[limit-1].id) if len(rows) > limit else None}

    @server.tool()
    async def list_operations(mission_id: str, cursor: str | None = None, limit: int = 20) -> dict[str, Any]:
        """Read actual operation states, identities and artifacts without replaying actions."""
        if not 1 <= limit <= 50:
            raise ValueError("invalid_limit")
        async with get_database().session() as db:
            mission = await owned_mission(db, UUID(mission_id))
            stmt = select(ToolOperationRow).join(RunRow, RunRow.id == ToolOperationRow.run_id).where(RunRow.mission_id == mission.id)
            if cursor:
                stmt = stmt.where(ToolOperationRow.operation_id > UUID(cursor))
            rows = list((await db.scalars(stmt.order_by(ToolOperationRow.operation_id).limit(limit+1))).all())
            return {"operations": [{"operation_id": str(r.operation_id), "tool": r.tool_name, "status": r.status,
                "artifact_ids": r.result_artifact_ids} for r in rows[:limit]],
                "next_cursor": str(rows[limit-1].operation_id) if len(rows) > limit else None}

    @server.tool()
    async def read_artifact(artifact_id: str, offset: int = 0, limit: int = 8192) -> dict[str, Any]:
        """Read a verified redacted UTF-8 original, with byte paging and provenance."""
        if offset < 0 or not 4 <= limit <= 16384:
            raise ValueError("invalid_artifact_page")
        async with get_database().session() as db:
            row = await db.get(ArtifactRow, UUID(artifact_id))
            parent = await db.get(SessionRow, row.session_id) if row and row.session_id else None
            if not parent or parent.owner_id != get_settings().owner_id or parent.status == "deleted":
                raise ValueError("artifact_not_found")
            assert row is not None
            row = await db.scalar(select(ArtifactRow).where(ArtifactRow.id == row.id, *visible_evidence(parent.id)))
            if not row or row.availability != "available":
                raise ValueError("artifact_not_available")
            return read_view(ArtifactStore(get_settings()), row, offset, limit)

    @server.resource("rexak://missions/{mission_id}")
    async def mission_resource(mission_id: str) -> str:
        """Read existing Mission progress as a resource."""
        return json.dumps(await get_mission(mission_id), ensure_ascii=False)

    @server.resource("rexak://artifacts/{artifact_id}")
    async def artifact_resource(artifact_id: str) -> str:
        """First bounded page of an original; use read_artifact for subsequent pages."""
        return json.dumps(await read_artifact(artifact_id), ensure_ascii=False)

    @server.tool()
    async def control_mission(mission_id: str, action: Literal["pause", "cancel", "resume"], idempotency_key: str, ctx: Context) -> dict[str, Any]:
        """Request pause/cancel/resume via the existing control service. Acceptance is not settlement."""
        from agent_workbench.api.routes import MissionControlInput
        from agent_workbench.api.routes import control_mission as existing_control

        request = ctx.request_context.request
        if request is None:
            raise ValueError("HTTP authenticated request required")
        return await existing_control(UUID(mission_id), request, MissionControlInput(action=action), idempotency_key)

    return server, MCPAccess(server.streamable_http_app())
