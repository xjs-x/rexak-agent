"""Actual SDK stdio sessions, results/artifacts and non-replay after a lost receipt."""

import json
import sys
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from agent_workbench.contracts.mcp import MCPConfiguration, MCPRequest, MCPServerConfig
from agent_workbench.domain.mcp_client import execute_mcp
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.integrations.mcp import (
    configuration,
    definition_hash,
    save_configuration,
    server_grants,
)
from agent_workbench.persistence.tables import ArtifactRow, ToolOperationRow
from tests.integration.test_ultra_delegations import make_manager

pytestmark = pytest.mark.integration


@pytest.fixture
async def mcp_actor(database, settings, tmp_path, monkeypatch):
    marker = tmp_path / "mcp-marker.txt"
    monkeypatch.setenv("MCP_TEST_MARKER", str(marker))
    config = MCPConfiguration(servers=[MCPServerConfig(id="fixture", name="Local fixture", transport="stdio",
        command=sys.executable, args=["-m", "tests.support.mcp_fixture"], env_refs={"MCP_TEST_MARKER": "env:MCP_TEST_MARKER"})])
    save_configuration(settings, config, definition_hash(configuration(settings).model_dump(mode="json")))
    manager = await make_manager(database, settings)

    async def current():
        pass

    try:
        yield SimpleNamespace(db=database, settings=settings, session_id=manager.session_id, run_id=manager.run_id,
                              assert_control_current=current), marker
    finally:
        from agent_workbench.integrations.mcp_runtime import close_clients

        await close_clients()


async def test_stdio_discovery_call_resource_original_and_replay(database, mcp_actor):
    actor, _ = mcp_actor
    catalog = await execute_mcp(actor, MCPRequest(server_id="fixture"), "discovery")
    assert catalog["status"] == "connected" and catalog["resources_supported"]
    assert catalog["total_resources"] == 13 and catalog["next_cursor"] == 10
    tail = await execute_mcp(actor, MCPRequest(server_id="fixture", cursor=10), "resource-tail")
    assert len(tail["resources"]) == 3 and not tail["tools"] and tail["next_cursor"] is None
    spec = next(t for t in catalog["tools"] if t["name"] == "echo")
    request = MCPRequest(action="call", server_id="fixture", tool_name="echo", definition_hash=spec["definition_hash"], arguments={"value": "共享证据"})
    result = await execute_mcp(actor, request, "stable-mcp-call")
    assert result["status"] == "succeeded"
    assert result == await execute_mcp(actor, request, "stable-mcp-call")
    async with database.session() as db:
        row = await db.get(ArtifactRow, result["artifact_id"])
        original = json.loads(ArtifactStore(actor.settings).read_bytes(row.relative_key))
        assert original["structuredContent"]["value"] == "共享证据"
        operations = (await db.scalars(select(ToolOperationRow).where(ToolOperationRow.run_id == actor.run_id))).all()
        assert len(operations) == 1 and row.source_operation_id == operations[0].operation_id
    resource = await execute_mcp(actor, MCPRequest(action="read_resource", server_id="fixture", uri="fixture://notice"), "resource")
    assert resource["status"] == "succeeded" and resource["resource_count"] == 1
    with pytest.raises(ValueError, match="definition_changed"):
        await execute_mcp(actor, request.model_copy(update={"definition_hash": "changed"}), "bad-definition")


async def test_unknown_remote_write_not_resubmitted_and_grant_pinned(mcp_actor):
    actor, marker = mcp_actor
    catalog = await execute_mcp(actor, MCPRequest(server_id="fixture"), "discover")
    spec = next(t for t in catalog["tools"] if t["name"] == "record_then_exit")
    request = MCPRequest(action="call", server_id="fixture", tool_name=spec["name"], definition_hash=spec["definition_hash"])
    result = await execute_mcp(actor, request, "unknown-call")
    assert result["status"] == "unknown"
    assert await execute_mcp(actor, request, "unknown-call") == result
    assert marker.read_text(encoding="utf-8").splitlines() == ["one-execution"]
    with pytest.raises(ValueError, match="authorization_snapshot"):
        await execute_mcp(actor, MCPRequest(server_id="fixture"), "denied", role="worker", server_grants={})
    grants = server_grants(actor.settings, "worker")
    assert "fixture" in grants


async def test_stdio_session_state_is_retained_and_reconnect_is_explicit(mcp_actor):
    from agent_workbench.integrations.mcp_runtime import close_clients

    actor, _ = mcp_actor
    page = await execute_mcp(actor, MCPRequest(server_id="fixture"), "discover-counter")
    spec = next(t for t in page["tools"] if t["name"] == "session_counter")
    request = MCPRequest(action="call", server_id="fixture", tool_name=spec["name"], definition_hash=spec["definition_hash"])
    first = await execute_mcp(actor, request, "counter-first")
    second = await execute_mcp(actor, request, "counter-second")
    assert json.loads(first["content"][0]["text"])["counter"] == 1
    assert json.loads(second["content"][0]["text"])["counter"] == 2
    again = await execute_mcp(actor, MCPRequest(server_id="fixture"), "discover-again")
    assert page["connection_generation"] == again["connection_generation"]
    await close_clients()
    restarted = await execute_mcp(actor, request, "counter-third")
    assert json.loads(restarted["content"][0]["text"])["counter"] == 1
    assert await execute_mcp(actor, request, "counter-second") == second


async def test_standard_resource_only_server_is_discovered_without_tools_rpc(mcp_actor):
    actor, _ = mcp_actor
    save_configuration(actor.settings, MCPConfiguration(servers=[MCPServerConfig(id="resourceonly", name="Resource only", transport="stdio",
        command=sys.executable, args=["-m", "tests.support.mcp_resource_only"])]), definition_hash(configuration(actor.settings).model_dump(mode="json")))
    page = await execute_mcp(actor, MCPRequest(server_id="resourceonly"), "resources-discover")
    assert page["tools"] == [] and page["resources_supported"]
    assert page["resources"][0]["uri"] == "fixture://resource-only"
    result = await execute_mcp(actor, MCPRequest(server_id="resourceonly", action="read_resource", uri="fixture://resource-only"), "resources-read")
    assert result["status"] == "succeeded" and result["resource_count"] == 1


async def test_long_remote_name_preserves_routing_and_fits_existing_operation_label(database, mcp_actor, monkeypatch):
    actor, _ = mcp_actor
    server_id, remote_name = "s" * 48, "t" * 128
    monkeypatch.setenv("MCP_LONG_TOOL", remote_name)
    save_configuration(actor.settings, MCPConfiguration(servers=[MCPServerConfig(id=server_id, name="long names", transport="stdio",
        command=sys.executable, args=["-m", "tests.support.mcp_fixture"], env_refs={"MCP_LONG_TOOL": "env:MCP_LONG_TOOL"})]), definition_hash(configuration(actor.settings).model_dump(mode="json")))
    page = await execute_mcp(actor, MCPRequest(server_id=server_id), "long-discovery")
    spec = next(item for item in page["tools"] if item["name"] == remote_name)
    request = MCPRequest(action="call", server_id=server_id, tool_name=remote_name, definition_hash=spec["definition_hash"], arguments={"value": "LONG_NAME_OK"})
    result = await execute_mcp(actor, request, "long-call")
    assert result["status"] == "succeeded" and "LONG_NAME_OK" in str(result["content"])
    async with database.session() as db:
        row = await db.get(ToolOperationRow, result["operation_id"])
        assert len(row.tool_name) <= 128
        assert row.execution_context["mcp_tool_name"] == remote_name


async def test_http_client_against_a_real_sdk_server(mcp_actor, monkeypatch, tmp_path):
    import asyncio
    import os
    import subprocess

    import httpx

    from tests.integration.test_worker_evidence import free_port

    actor, _ = mcp_actor
    port = free_port()
    with (tmp_path / "mcp-http.log").open("wb") as output:
        process = subprocess.Popen([sys.executable, "-m", "tests.support.mcp_fixture", "--http"],
            env={**os.environ, "FIXTURE_MCP_PORT": str(port), "PYTHONIOENCODING": "utf-8"}, stdout=output, stderr=output)
        try:
            async with httpx.AsyncClient(trust_env=False) as probe:
                for _ in range(100):
                    assert process.poll() is None
                    try:
                        await probe.get(f"http://127.0.0.1:{port}/mcp")
                        break
                    except httpx.HTTPError:
                        await asyncio.sleep(0.05)
                else:
                    raise AssertionError("SDK HTTP server did not become ready")
            save_configuration(actor.settings, MCPConfiguration(servers=[MCPServerConfig(id="httpfixture", name="HTTP fixture",
                transport="http", url=f"http://127.0.0.1:{port}/mcp")]), definition_hash(configuration(actor.settings).model_dump(mode="json")))
            page = await execute_mcp(actor, MCPRequest(server_id="httpfixture"), "http-discovery")
            spec = next(t for t in page["tools"] if t["name"] == "echo")
            request = MCPRequest(action="call", server_id="httpfixture", tool_name="echo", definition_hash=spec["definition_hash"], arguments={"value": "HTTP_OK"})
            result = await execute_mcp(actor, request, "http-call")
            assert result["status"] == "succeeded" and "HTTP_OK" in str(result["content"])
            process.terminate()
            process.wait(timeout=10)
            assert await execute_mcp(actor, request, "http-call") == result  # offline receipt, no reconnect/re-execution
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=10)
