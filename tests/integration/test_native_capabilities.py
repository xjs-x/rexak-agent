"""Real Pi/A2A/HTTP/DB, deterministic provider only; no claimed efficiency uplift."""

import sys

import pytest
from sqlalchemy import select

from agent_workbench.contracts.delegation import DelegationInput
from agent_workbench.contracts.mcp import MCPConfiguration, MCPServerConfig
from agent_workbench.domain.collaboration import CollaborationService
from agent_workbench.integrations.mcp import configuration, definition_hash, save_configuration
from agent_workbench.persistence.tables import DelegationCollaborationRow, ToolOperationRow
from tests.integration.test_ultra_delegations import make_manager
from tests.integration.test_worker_evidence import evidence_runtime  # noqa: F401

pytestmark = pytest.mark.integration


async def test_native_worker_mcp_gateway_retains_operation_provenance(database, evidence_runtime):  # noqa: F811
    cfg = evidence_runtime
    save_configuration(cfg, MCPConfiguration(servers=[MCPServerConfig(id="fixture", name="fixture", transport="stdio",
        command=sys.executable, args=["-m", "tests.support.mcp_fixture"])]), definition_hash(configuration(cfg).model_dump(mode="json")))
    manager = await make_manager(database, cfg)
    worker = await manager.delegate("mcp-native", DelegationInput(objective="MCP_TASK: call a harmless structured capability"),
        owner="test-owner", generation=1, control_version=0)
    result = await manager.wait(worker.id, 25)
    assert result.state == "completed", result.model_dump()
    assert "WORKER_MCP_OK" in result.summary, result.summary
    async with database.session() as db:
        row = await db.scalar(select(ToolOperationRow).where(ToolOperationRow.run_id == manager.run_id,
            ToolOperationRow.tool_name == "mcp__fixture__echo"))
        assert row.status == "succeeded" and row.result_artifact_ids
        assert row.execution_context["agent_delegation_id"] == str(worker.id)


async def test_native_peer_message_delivered_and_consumed_without_main_relay(database, evidence_runtime):  # noqa: F811
    cfg = evidence_runtime
    manager = await make_manager(database, cfg)
    target = await manager.delegate("peer-target", DelegationInput(objective="PEER_TARGET: await an important peer observation"),
        owner="test-owner", generation=1, control_version=0)
    source = await manager.delegate("peer-source", DelegationInput(objective=f"PEER_SOURCE TARGET={target.id}"),
        owner="test-owner", generation=1, control_version=0)
    result = await manager.wait(target.id, 25)
    assert result.state == "completed" and "PEER_NOTICE_OK" in result.summary, result.model_dump()
    assert (await manager.wait(source.id, 10)).state == "completed"
    receipts = await CollaborationService(database, cfg).message_receipts(manager.session_id, manager.run_id, target.id)
    assert receipts[0]["status"] == "consumed"
    async with database.session() as db:
        row = await db.scalar(select(DelegationCollaborationRow).where(DelegationCollaborationRow.delegation_id == target.id,
            DelegationCollaborationRow.direction == "message"))
        assert row.payload["source_delegation_id"] == str(source.id)


async def test_mcp_only_worker_cannot_settle_an_unknown_operation_as_completed(database, evidence_runtime):  # noqa: F811
    cfg = evidence_runtime
    save_configuration(cfg, MCPConfiguration(servers=[MCPServerConfig(id="fixture", name="fixture", transport="stdio",
        command=sys.executable, args=["-m", "tests.support.mcp_fixture"])]), definition_hash(configuration(cfg).model_dump(mode="json")))
    manager = await make_manager(database, cfg)
    worker = await manager.delegate("mcp-unknown", DelegationInput(objective="MCP_TASK UNKNOWN_MCP"),
        owner="test-owner", generation=1, control_version=0)
    result = await manager.wait(worker.id, 20)
    assert result.state == "unknown" and result.diagnostic == "mcp_operation_unresolved", result.model_dump()
    async with database.session() as db:
        operation = await db.scalar(select(ToolOperationRow).where(ToolOperationRow.run_id == manager.run_id))
        assert operation.status == "unknown"
