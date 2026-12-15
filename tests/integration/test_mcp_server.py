"""Official SDK over ASGI HTTP: auth, real domain reads/resources and control acceptance."""

import json

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextResourceContents
from pydantic import AnyUrl

from agent_workbench.api.app import create_app
from agent_workbench.api.auth import LocalAuth
from agent_workbench.contracts.mcp import MCPConfiguration
from agent_workbench.integrations.mcp import configuration, definition_hash, save_configuration
from tests.integration.test_mission_lifecycle import make_mission
from tests.integration.test_worker_evidence import artifact

pytestmark = pytest.mark.integration


async def test_standard_mcp_http_reads_domain_and_preserves_control_semantics(
    database, settings, monkeypatch
):
    cfg = settings.model_copy(update={"access_token": "mcp-protocol-fixture-token"})
    monkeypatch.setattr("agent_workbench.api.mcp_server.get_settings", lambda: cfg)
    monkeypatch.setattr("agent_workbench.api.mcp_server.get_database", lambda: database)
    monkeypatch.setattr("agent_workbench.api.routes.get_auth", lambda: LocalAuth(cfg))
    monkeypatch.setattr("agent_workbench.api.routes.get_settings", lambda: cfg)
    monkeypatch.setattr("agent_workbench.persistence.db.get_database", lambda: database)
    save_configuration(
        cfg,
        MCPConfiguration(expose_server=True),
        definition_hash(configuration(cfg).model_dump(mode="json")),
    )
    sid, _rid, mid, _ = await make_mission(database, cfg)
    ref = await artifact(database, cfg, sid, "本地协作成果".encode())
    app = create_app()

    def factory(headers=None, timeout=None, auth=None):
        return httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            headers=headers,
            timeout=timeout,
            auth=auth,
            trust_env=False,
        )

    def content(result):
        assert not result.isError, result
        return result.structuredContent or json.loads(result.content[0].text)

    async with app.state.mcp_server.session_manager.run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1"
        ) as raw:
            assert (await raw.post("/mcp/", json={})).status_code == 401
        async with (
            factory(headers={"Authorization": "Bearer " + cfg.access_token}) as http_client,
            streamable_http_client("http://127.0.0.1:8770/mcp/", http_client=http_client) as (
                read,
                write,
                _,
            ),
            ClientSession(read, write) as client,
        ):
            await client.initialize()
            names = {t.name for t in (await client.list_tools()).tools}
            assert {
                "list_missions",
                "get_mission",
                "list_work_items",
                "list_delegations",
                "list_operations",
                "read_artifact",
                "control_mission",
            } <= names
            listed = content(await client.call_tool("list_missions"))
            assert str(mid) in {row["id"] for row in listed["missions"]}
            detail = content(await client.call_tool("get_mission", {"mission_id": str(mid)}))
            assert detail["mission_id"] == str(mid)
            original = content(await client.call_tool("read_artifact", {"artifact_id": str(ref)}))
            assert original["text"] == "本地协作成果" and original["sha256"]
            templates = await client.list_resource_templates()
            assert len(templates.resourceTemplates) == 2
            resource = await client.read_resource(AnyUrl(f"rexak://missions/{mid}"))
            assert isinstance(resource.contents[0], TextResourceContents)
            assert str(mid) in resource.contents[0].text
            accepted = content(
                await client.call_tool(
                    "control_mission",
                    {"mission_id": str(mid), "action": "pause", "idempotency_key": "mcp-pause"},
                )
            )
            assert accepted["command_id"]
