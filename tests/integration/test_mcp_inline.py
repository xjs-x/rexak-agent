"""Actual stdio calls through the authenticated callback and existing inline identities."""

import sys
from uuid import UUID

import pytest
from sqlalchemy import select
from starlette.requests import Request

from agent_workbench.api.mcp import WorkerMCPRequest, worker_mcp_client
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.mcp import MCPConfiguration, MCPRequest, MCPServerConfig
from agent_workbench.domain.collaboration import collaboration_signature
from agent_workbench.integrations.mcp import (
    configuration,
    definition_hash,
    save_configuration,
    server_grants,
)
from agent_workbench.integrations.mcp_runtime import close_clients
from agent_workbench.persistence.tables import AgentDelegationRow, ToolOperationRow, WorkItemRow
from tests.integration.test_work_items import (
    TOKEN,
    _create_t2,
    make_mission,
    patch_transport,
    worker_call,
)
from tests.integration.test_work_items import isolate_work_items as isolate_work_items

pytestmark = pytest.mark.integration


async def test_inline_mcp_identity_budget_and_replay_bind_the_active_work_item(database, settings, monkeypatch):
    cfg = settings.model_copy(update={"ultra_worker_token": TOKEN})
    monkeypatch.setattr("agent_workbench.api.mcp.get_settings", lambda: cfg)
    monkeypatch.setattr("agent_workbench.api.mcp.get_database", lambda: database)
    save_configuration(cfg, MCPConfiguration(servers=[MCPServerConfig(id="fixture", name="fixture", transport="stdio",
        command=sys.executable, args=["-m", "tests.support.mcp_fixture"])]), definition_hash(configuration(cfg).model_dump(mode="json")))
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    async with database.transaction() as db:
        host = await db.get(AgentDelegationRow, fixture.worker_id)
        host.authorization_snapshot = {**host.authorization_snapshot, "mcp_servers": server_grants(cfg, "worker"),
            "tool_allowlist": [*host.authorization_snapshot["tool_allowlist"], "mcp_client"]}
        identity = {"task_id": host.a2a_task_id, "worker_id": host.worker_id, "context_id": host.context_id}

    async def call(value, call_id, work_id=None):
        body = WorkerMCPRequest(**identity, summary="MCP", tool_call_id=call_id, request=value, work_item_id=work_id)
        token = collaboration_signature(TOKEN, fixture.worker_id, body)
        request = Request({"type": "http", "headers": [(b"authorization", ("Bearer " + token).encode())]})
        return await worker_mcp_client(fixture.worker_id, body, request)

    from agent_workbench.domain.collaboration import CollaborationService
    original_locked = CollaborationService.locked
    checks = []
    async def counted_locked(self, db, ident):
        checks.append(ident)
        return await original_locked(self, db, ident)
    monkeypatch.setattr(CollaborationService, "locked", counted_locked)
    try:
        catalog = await call(MCPRequest(server_id="fixture"), "discover")
        spec = next(item for item in catalog["tools"] if item["name"] == "echo")
        value = MCPRequest(server_id="fixture", action="call", tool_name="echo", definition_hash=spec["definition_hash"], arguments={"value": "INLINE_MCP"})
        created = await _create_t2(database, cfg, fixture, call_id="inline-mcp-one", start_inline=True)
        item_id, attempt_id = UUID(created["work_item"]["id"]), created["attempt_id"]
        checks.clear()
        first = await call(value, "one-external-call", item_id)
        assert len(checks) == 2
        checks.clear()
        assert first == await call(value, "one-external-call", item_id)
        assert len(checks) == 1
        async with database.session() as db:
            operation = await db.scalar(select(ToolOperationRow).where(ToolOperationRow.operation_id == UUID(str(first["operation_id"]))))
            assert operation.execution_context["agent_delegation_id"] == attempt_id
            assert operation.execution_context["work_item_id"] == str(item_id)
            assert (await db.get(WorkItemRow, item_id)).operations_used == 1
        finished = await worker_call(database, cfg, fixture.worker_id, tool="work_item", phase="step", call_id="finish-first",
            arguments={"action": "finish", "work_item_id": str(item_id), "summary": "done"})
        assert finished["ok"]
        second = await _create_t2(database, cfg, fixture, call_id="inline-mcp-two", start_inline=True)
        with pytest.raises(ApiError):
            await call(value, "one-external-call", UUID(second["work_item"]["id"]))

        # Revocation after the first guard must still fail admission under the write lock.
        checks.clear()
        async def revoke_after_guard(self, db, ident):
            row = await counted_locked(self, db, ident)
            if len(checks) == 1:
                row.cancel_requested = True
            return row
        monkeypatch.setattr(CollaborationService, "locked", revoke_after_guard)
        with pytest.raises(ApiError):
            await call(value, "revoked-call", UUID(second["work_item"]["id"]))
        assert len(checks) == 2
    finally:
        await close_clients()
