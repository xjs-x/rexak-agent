"""MCP configuration and capability calls; browser and Worker auth stay distinct."""

from types import SimpleNamespace
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel

from agent_workbench.api.auth import LocalAuth
from agent_workbench.config.settings import get_settings
from agent_workbench.contracts.collaboration import WorkerFindingRequest
from agent_workbench.contracts.enums import ErrorCode
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.mcp import MCPConfiguration, MCPConfigurationRead, MCPRequest
from agent_workbench.domain.collaboration import CollaborationService
from agent_workbench.domain.mcp_client import execute_mcp
from agent_workbench.integrations.mcp import (
    configuration,
    connection,
    definition_hash,
    discover,
    save_configuration,
)
from agent_workbench.persistence.db import get_database

router = APIRouter(prefix="/api", tags=["mcp"])


class MCPConfigurationUpdate(BaseModel):
    configuration: MCPConfiguration
    expected_revision: str


class WorkerMCPRequest(WorkerFindingRequest):
    request: MCPRequest


def authorize(request, *, write=False):
    auth = LocalAuth(get_settings())
    auth.check_origin(request)
    ticket = auth.require_session(request)
    if write:
        auth.require_csrf(request, ticket)


@router.get("/mcp/configuration", response_model=MCPConfigurationRead)
async def read_mcp_configuration(request: Request) -> dict:
    authorize(request)
    config = configuration(get_settings())
    return {"configuration": config.model_dump(mode="json"), "revision": definition_hash(config.model_dump(mode="json"))}


@router.put("/mcp/configuration", response_model=MCPConfigurationRead)
async def update_mcp_configuration(body: MCPConfigurationUpdate, request: Request) -> dict:
    authorize(request, write=True)
    try:
        revision = save_configuration(get_settings(), body.configuration, body.expected_revision)
    except ValueError as exc:
        raise ApiError(ErrorCode.CONFLICT, str(exc)) from exc
    return {"revision": revision, "configuration": body.configuration.model_dump(mode="json")}


@router.post("/mcp/servers/{server_id}/discover")
async def discover_mcp_server(server_id: str, request: Request) -> dict:
    authorize(request, write=True)
    server = next((s for s in configuration(get_settings()).servers if s.id == server_id and s.enabled), None)
    if server is None:
        raise ApiError(ErrorCode.NOT_FOUND, "MCP 服务未启用")
    try:
        async with connection(server, get_settings()) as client:
            return await discover(client, server)
    except Exception as exc:
        # Discovery has no remote tool side effect; expose an explicit failed connection.
        raise ApiError(ErrorCode.EXECUTOR_UNAVAILABLE, f"MCP discovery failed: {type(exc).__name__}") from exc


@router.post("/internal/delegations/{delegation_id}/mcp-client", include_in_schema=False)
async def worker_mcp_client(delegation_id: UUID, body: WorkerMCPRequest, request: Request):
    settings, database = get_settings(), get_database()
    service = CollaborationService(database, settings)
    await service.authenticate(delegation_id, body, request.headers.get("Authorization", "").removeprefix("Bearer "))

    async def authorize_operation(db):
        row = await service.locked(db, delegation_id)
        if ("mcp_client" not in row.authorization_snapshot.get("tool_allowlist", [])
                or row.context_id != body.context_id or row.a2a_task_id not in {None, body.task_id}
                or row.worker_id not in {None, str(body.worker_id)}):
            raise ApiError(ErrorCode.FORBIDDEN, "Worker MCP 授权无效")
        attribution = row
        if body.work_item_id:
            from agent_workbench.domain.work_item_inline import find_active

            attribution = await find_active(db, row, body.work_item_id)
            if not attribution or attribution.context_id != body.context_id:
                raise ApiError(ErrorCode.CONFLICT, "MCP 操作不属于当前内联尝试")
        return {"agent_delegation_id": str(attribution.id), "work_item_id": str(attribution.work_item_id) if attribution.work_item_id else None,
                "context_id": str(body.context_id), "host_delegation_id": str(row.id)}

    async def guard_current():
        async with database.transaction() as db:
            await authorize_operation(db)

    if not body.request.server_id:
        await guard_current()
    async with database.session() as db:
        from agent_workbench.persistence.tables import AgentDelegationRow

        row = await db.get(AgentDelegationRow, delegation_id)
        assert row is not None
        actor = SimpleNamespace(settings=settings, db=database, session_id=row.parent_session_id,
            run_id=row.parent_run_id, execution_delegation_id=str(row.id), work_item_id=body.work_item_id,
            assert_control_current=guard_current, authorize_operation=authorize_operation)
        grants = row.authorization_snapshot.get("mcp_servers", {})
    if not body.request.server_id:
        return {"servers": [{"id": s.id, "name": s.name, "transport": s.transport} for s in configuration(settings).servers if s.id in grants]}
    return await execute_mcp(actor, body.request, body.tool_call_id, role="worker", server_grants=grants)
