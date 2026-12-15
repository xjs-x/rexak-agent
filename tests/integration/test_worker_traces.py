"""Real PostgreSQL projections and existing evidence receipt path; no model calls."""

import hashlib
import json
from uuid import uuid4

import pytest
from sqlalchemy import text

from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.worker_evidence import WorkerEvidenceRequest
from agent_workbench.contracts.worker_traces import TRACE_TOOLS, TraceQuery
from agent_workbench.domain.worker_evidence import evidence_signature
from agent_workbench.domain.worker_traces import TraceScope, query_traces
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    RunRow,
    ToolOperationRow,
)
from tests.integration.test_worker_evidence import (  # noqa: F401
    artifact,
    evidence_case,
    evidence_runtime,
)

pytestmark = pytest.mark.integration


async def add_source(database, manager, cfg):
    """A's useful observation is never a finding; the original exceeds the preview."""
    source, operation = uuid4(), uuid4()
    async with database.transaction() as db:
        run = await db.get(RunRow, manager.run_id)
        db.add(AgentDelegationRow(id=source, parent_session_id=manager.session_id, parent_run_id=manager.run_id,
            mission_id=run.mission_id,
            parent_tool_call_id=str(source), request_digest="a" * 64, context_id=uuid4(),
            handoff_snapshot={}, objective="核对排期通知", context_refs=[], authorization_snapshot={},
            state="completed", summary="", cancel_requested=False))
        await db.flush()
        db.add(ToolOperationRow(operation_id=operation, run_id=manager.run_id, session_id=manager.session_id,
            tool_call_id=str(operation), tool_name="pi.bash", request_digest="b" * 64,
            effect_class="read", execution_context={"agent_delegation_id": str(source)}, status="succeeded"))
        await db.execute(text("""INSERT INTO ultra_worker.requests(request_id,digest,task_id,worker_id,payload,phase)
            VALUES (:id,'x',:task,:worker,'{}','complete')"""), {"id": source, "task": str(source), "worker": uuid4()})
        message = json.dumps({"content": {"truncated": True, "preview": "notice starts here"}})
        await db.execute(text("""INSERT INTO ultra_worker.visible_events(request_id,sequence,role,message,sha256)
            VALUES(:id,1,'toolResult',CAST(:msg AS jsonb),:hash)"""),
            {"id": source, "msg": message, "hash": hashlib.sha256(message.encode()).hexdigest()})
    ref = await artifact(database, cfg, manager.session_id,
        (f"source={source}\nnotice starts here\n" + "padding\n" * 1600 + "CANCELLED_WEDNESDAY 周三停用\n").encode(), "排期原件")
    async with database.transaction() as db:
        row = await db.get(ArtifactRow, ref)
        row.source_operation_id = operation
    return source, operation, ref


async def test_cross_worker_search_original_then_evidence_receipt(database, evidence_case):  # noqa: F811
    manager, service, call, caller, cfg = evidence_case
    source, operation, ref = await add_source(database, manager, cfg)
    async with database.transaction() as db:
        row = await db.get(AgentDelegationRow, caller)
        row.authorization_snapshot = {**row.authorization_snapshot, "tool_allowlist": ["list_evidence", "read_evidence", *TRACE_TOOLS]}
    async with database.session() as db:
        row = await db.get(AgentDelegationRow, caller)
        identity = {"task_id": row.a2a_task_id or "unused", "worker_id": uuid4(), "context_id": row.context_id}
    # Fixture owns the real authenticated identity; call through its evidence service wrapper.
    original_call = call
    # Use metadata from one successful authenticated read, then inspect the bound row.
    await original_call(action="list")
    async with database.session() as db:
        row = await db.get(AgentDelegationRow, caller)
        identity.update(task_id=row.a2a_task_id, worker_id=row.worker_id)
    value = WorkerEvidenceRequest(**identity, tool_call_id="cross-search", action="traces",
        trace=TraceQuery(action="search", query="CANCELLED_WEDNESDAY"))
    page = await service.handle(caller, value, evidence_signature(cfg.ultra_worker_token, caller, value))
    assert page["items"] and page["items"][0]["artifact_id"] == str(ref)
    hit = page["items"][0]
    assert hit["delegation_id"] == str(source) and hit["operation_id"] == str(operation)
    assert hit["matched_in"] == "verified_redacted_artifact"
    assert await service.handle(caller, value, evidence_signature(cfg.ultra_worker_token, caller, value)) == page
    read = await call(artifact_id=ref, offset=11000, limit=8192)
    assert read["ok"] and read["read_ref"]["artifact_id"] == str(ref)
    assert "CANCELLED_WEDNESDAY" in read["data"]["text"]
    assert page["coverage"]["full_history_guaranteed"] is False


async def test_process_pagination_scope_and_legacy(database, evidence_case):  # noqa: F811
    manager, _, _, caller, cfg = evidence_case
    source, _, _ = await add_source(database, manager, cfg)
    scope = TraceScope(manager.session_id, None, manager.run_id)
    async with database.session() as db:
        first = await query_traces(db, cfg, scope, TraceQuery(action="get", delegation_id=source, limit=1))
        assert first.has_more and first.next_cursor
        second = await query_traces(db, cfg, scope, TraceQuery(action="get", delegation_id=source, limit=1, cursor=first.next_cursor))
        assert first.items[0]["step_ref"] != second.items[0]["step_ref"]
        with pytest.raises(ValueError, match="cursor"):
            await query_traces(db, cfg, scope, TraceQuery(action="get", delegation_id=caller, limit=1, cursor=first.next_cursor))
        foreign = await query_traces(db, cfg, TraceScope(uuid4(), None, manager.run_id), TraceQuery(action="get", delegation_id=source))
        assert foreign.items == []
        legacy = await query_traces(db, cfg, scope, TraceQuery(action="get", delegation_id=caller))
        assert legacy.items == [] and not legacy.has_more


async def test_archived_visible_body_and_source_integrity(database, evidence_case):  # noqa: F811
    manager, _, _, _, cfg = evidence_case
    source, _, ref = await add_source(database, manager, cfg)
    archived = await artifact(database, cfg, manager.session_id, b'{"content":[{"type":"text","text":"ARCHIVE_ONLY"}]}', "long message",
        captured_by_identity=f"pi-visible:{source}:2")
    scope = TraceScope(manager.session_id, None, manager.run_id)
    async with database.session() as db:
        page = await query_traces(db, cfg, scope, TraceQuery(action="search", query="ARCHIVE_ONLY"))
        assert page.items[0]["artifact_id"] == str(archived)
        assert page.items[0]["status"] == "model_output"
        row = await db.get(ArtifactRow, ref)
        key = row.relative_key
    from agent_workbench.evidence.artifacts import ArtifactStore

    ArtifactStore(cfg).resolve(key).write_bytes(b"tampered")
    async with database.session() as db:
        page = await query_traces(db, cfg, scope, TraceQuery(action="search", query="CANCELLED_WEDNESDAY"))
        assert not page.items and page.coverage["skipped_sources"]


async def test_existing_delegation_not_silently_granted_trace_access(database, evidence_case):  # noqa: F811
    _, service, call, caller, cfg = evidence_case
    await call(action="list")
    async with database.session() as db:
        row = await db.get(AgentDelegationRow, caller)
        value = WorkerEvidenceRequest(task_id=row.a2a_task_id, worker_id=row.worker_id, context_id=row.context_id,
            tool_call_id="denied-search", action="traces", trace=TraceQuery())
    with pytest.raises(ApiError):
        await service.handle(caller, value, evidence_signature(cfg.ultra_worker_token, caller, value))


async def test_native_pi_discovers_peer_process_and_reads_original(database, evidence_runtime):  # noqa: F811
    from agent_workbench.contracts.delegation import DelegationInput, WorkerResult
    from agent_workbench.evidence.artifacts import ArtifactStore
    from tests.integration.test_ultra_delegations import make_manager

    manager = await make_manager(database, evidence_runtime)
    source, _, ref = await add_source(database, manager, evidence_runtime)
    row = await manager.delegate("trace-consumer", DelegationInput(objective="TRACE_TASK: recover a useful prior observation"),
        owner="test-owner", generation=1, control_version=0)
    result = await manager.wait(row.id, 20)
    assert result.state == "completed", result.summary
    assert "CANCELLED_WEDNESDAY" in result.summary, result.summary
    async with database.session() as db:
        saved = await db.get(ArtifactRow, result.result_artifact_id)
        output = WorkerResult.model_validate_json(ArtifactStore(evidence_runtime).read_bytes(saved.relative_key))
        assert str(ref) in output.evidence_refs
        assert output.evidence_reads[0].artifact_id == ref
        assert source != row.id
