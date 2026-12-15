"""MCP capability execution uses existing Operation/Artifact identities, never task scheduling."""

import asyncio
import hashlib
import json
from uuid import uuid5

import jsonschema
from pydantic import AnyUrl

from agent_workbench.contracts.enums import ToolEffectClass
from agent_workbench.contracts.mcp import MCPRequest
from agent_workbench.evidence.redaction import redact_api_value
from agent_workbench.integrations.mcp import configuration, discover
from agent_workbench.integrations.mcp_runtime import managed_connection
from agent_workbench.persistence.repositories import ArtifactRepository
from agent_workbench.tools.operation import OperationRegistry


def operation_tool_name(server_id: str, remote_name: str) -> str:
    """Fit the existing ledger label; routing/digests retain the full remote name."""
    label = f"mcp__{server_id}__{remote_name}"
    return label if len(label) <= 128 else f"mcp__{server_id}__{hashlib.sha256(remote_name.encode()).hexdigest()[:32]}"


async def execute_mcp(actor, request: MCPRequest, tool_call_id: str, *, role="main", server_grants=None) -> dict:
    if not tool_call_id:
        raise ValueError("MCP calls require a stable ToolCall id")
    server = next((s for s in configuration(actor.settings).servers if s.id == request.server_id and s.enabled and role in s.roles), None)
    if server is None:
        raise ValueError("mcp_server_not_available_for_role")
    if server_grants is not None:
        from agent_workbench.integrations.mcp import definition_hash

        if server_grants.get(server.id) != definition_hash(server.model_dump(mode="json")):
            raise ValueError("mcp_server_not_in_current_authorization_snapshot")
    await actor.assert_control_current()
    tool_name = operation_tool_name(server.id, request.tool_name or "read_resource")
    logical_call = f"mcp:{getattr(actor, 'execution_delegation_id', None) or actor.run_id}:{hashlib.sha256(tool_call_id.encode()).hexdigest()[:48]}"
    arguments = request.model_dump(mode="json")
    if getattr(actor, "work_item_id", None) is not None:
        arguments["work_item_id"] = str(actor.work_item_id)

    def existing_result(prepared):
        return prepared.row.result_snapshot or {"operation_id": str(prepared.operation_id), "status": prepared.row.status,
            "summary": "Existing MCP operation; reconcile its result before any explicit retest. It was not resubmitted."}

    if request.action != "discover":
        # A saved receipt remains readable when the external service is offline.
        from agent_workbench.persistence.repositories import ToolOperationRepository

        async with actor.db.transaction() as db:
            existing = await ToolOperationRepository(db).find_by_tool_call(actor.run_id, logical_call)
            if existing is not None:
                prepared = await OperationRegistry(db).prepare(run_id=actor.run_id, session_id=actor.session_id,
                    tool_call_id=logical_call, tool_name=tool_name, arguments=arguments,
                    effect_class=ToolEffectClass(existing.effect_class), policy_revision=existing.policy_revision,
                    scope_revision=existing.scope_revision)
                return existing_result(prepared)
    async with managed_connection(actor, server) as (client, lifetime):
        catalog = {**await discover(client, server), **lifetime}
        if request.action == "discover":
            tools = catalog["tools"]
            total = max(len(tools), len(catalog["resources"]), len(catalog["resource_templates"]))
            return {**catalog, "tools": tools[request.cursor:request.cursor+request.limit],
                "total_tools": len(tools), "total_resources": len(catalog["resources"]),
                "total_resource_templates": len(catalog["resource_templates"]),
                "next_cursor": request.cursor+request.limit if request.cursor+request.limit < total else None,
                "resources": catalog["resources"][request.cursor:request.cursor+request.limit],
                "resource_templates": catalog["resource_templates"][request.cursor:request.cursor+request.limit]}
        spec = None
        if request.action == "call":
            spec = next((t for t in catalog["tools"] if t["name"] == request.tool_name), None)
            if spec is None or spec["definition_hash"] != request.definition_hash:
                raise ValueError("mcp_tool_definition_changed_rediscover")
            jsonschema.validate(request.arguments, spec["parameters"])
        elif not request.uri or not catalog["resources_supported"]:
            raise ValueError("mcp_resource_not_available")
        if not getattr(actor, "authorize_operation", None):
            await actor.assert_control_current()
        async with actor.db.transaction() as db:
            extra = await actor.authorize_operation(db) if getattr(actor, "authorize_operation", None) else {
                "agent_delegation_id": getattr(actor, "execution_delegation_id", None)}
            prepared = await OperationRegistry(db).prepare(run_id=actor.run_id, session_id=actor.session_id,
                tool_call_id=logical_call, tool_name=tool_name, arguments=arguments,
                effect_class=ToolEffectClass.READ_ONLY if request.action == "read_resource" or (spec and spec["read_only_hint"]) else ToolEffectClass.SIDE_EFFECTING,
                policy_revision=1, scope_revision=1,
                context_extra={"mcp_server_id": server.id, "mcp_tool_name": request.tool_name or "read_resource", **extra})
            operation_id = prepared.operation_id
            if prepared.replayed:
                return existing_result(prepared)
            if extra.get("work_item_id"):
                from agent_workbench.domain.worker_tools import _consume_work_item_operation
                from agent_workbench.persistence.tables import AgentDelegationRow

                await _consume_work_item_operation(db, await db.get(AgentDelegationRow, extra["agent_delegation_id"]))
        try:
            if request.action == "call":
                assert request.tool_name is not None
                raw = await client.call_tool(request.tool_name, request.arguments)
            else:
                assert request.uri is not None
                raw = await client.read_resource(AnyUrl(request.uri))
            result = raw.model_dump(mode="json", by_alias=True)
        except BaseException as exc:
            # A transport/cancel after admission cannot prove that a remote write did not run.
            from agent_workbench.persistence.tables import ToolOperationRow

            async with actor.db.transaction() as db:
                operation = await db.get(ToolOperationRow, operation_id, with_for_update=True)
                operation.status = "unknown"
                operation.result_snapshot = {"operation_id": str(operation_id), "status": "unknown",
                    "summary": "MCP call outcome is unknown; do not repeat the operation automatically.", "error_type": type(exc).__name__}
                uncertain = operation.result_snapshot
            from agent_workbench.integrations.mcp_runtime import invalidate

            await invalidate(client)
            if isinstance(exc, asyncio.CancelledError) or not isinstance(exc, Exception):
                raise
            return uncertain
        from agent_workbench.evidence.artifacts import ArtifactStore
        from agent_workbench.persistence.tables import ToolOperationRow

        store = ArtifactStore(actor.settings)
        stored = await asyncio.to_thread(store.write_bytes, json.dumps(result, ensure_ascii=False).encode(), media_type="application/json")
        async with actor.db.transaction() as db:
            artifact = await ArtifactRepository(db).create(artifact_id=uuid5(operation_id, "mcp-result"),
                sha256=stored.sha256, byte_size=stored.byte_size, relative_key=stored.relative_key, media_type=stored.media_type,
                session_id=actor.session_id, source_operation_id=operation_id, captured_at=stored.captured_at,
                captured_by_identity=f"mcp:{server.id}", sensitivity="internal", availability="available", summary=f"MCP {server.id} result")
            # Preserve every block/structuredContent in the original; only a bounded view enters the model.
            view = {"operation_id": str(operation_id), "status": "failed" if result.get("isError") else "succeeded",
                "artifact_id": str(artifact.id), "sha256": artifact.sha256,
                "content": [{"type": b.get("type", "resource"), "text": str(redact_api_value(b.get("text", "")))[:3000]} for b in result.get("content", [])[:8]],
                "resource_count": len(result.get("contents", [])), "structured_content_available": "structuredContent" in result,
                "summary": "Original typed MCP result saved as Artifact; read it for complete data.", "truncated": True}
            row = await db.get(ToolOperationRow, operation_id, with_for_update=True)
            row.status, row.result_snapshot, row.result_artifact_ids = view["status"], view, [str(artifact.id)]
        return view
