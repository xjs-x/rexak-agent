"""Shared observations and peer routing reuse the existing durable collaboration log."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from agent_workbench.contracts.collaboration import WorkerFindingRequest, WorkerPeerMessageRequest
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.worker_traces import TraceQuery
from agent_workbench.domain.collaboration import CollaborationService, collaboration_signature
from agent_workbench.domain.mission_changes import mission_changes
from agent_workbench.domain.worker_traces import TraceScope, query_traces
from agent_workbench.execution.a2a_worker import A2AWorkerClient
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    DelegationCollaborationRow,
    MissionEventRow,
    MissionRow,
)
from tests.integration.test_mission_lifecycle import make_mission
from tests.integration.test_ultra_delegations import TOKEN

pytestmark = pytest.mark.integration


@pytest.fixture
async def peers(database, settings, monkeypatch):
    cfg = settings.model_copy(update={"ultra_worker_token": TOKEN})
    sid, rid, mid, ids = await make_mission(database, cfg, workers=2)
    identities = {}
    async with database.transaction() as db:
        for ident in ids:
            row = await db.get(AgentDelegationRow, ident)
            row.state, row.a2a_task_id, row.worker_id = "working", str(uuid4()), str(uuid4())
            row.authorization_snapshot = {**row.authorization_snapshot, "tool_allowlist": ["publish_observation", "report_finding", "send_worker_message"]}
            identities[ident] = {"task_id": row.a2a_task_id, "worker_id": row.worker_id, "context_id": row.context_id}

    async def lookup(_client, ident):
        identity = identities[ident]
        return {"phase": "running", "task_id": identity["task_id"], "worker_id": identity["worker_id"],
                "task": {"contextId": str(identity["context_id"])}}

    monkeypatch.setattr(A2AWorkerClient, "lookup", lookup)
    return cfg, sid, rid, mid, ids, identities


async def test_observation_shared_without_wakeup_and_important_refutation_wakes(database, peers):
    cfg, sid, rid, mid, ids, identities = peers
    service = CollaborationService(database, cfg)
    value = WorkerFindingRequest(**identities[ids[0]], tool_call_id="observation", summary="周三排期仍待核对",
                                 observation_kind="hypothesis", notify_main=False)
    first = await service.report(ids[0], value, collaboration_signature(TOKEN, ids[0], value))
    assert first == await service.report(ids[0], value, collaboration_signature(TOKEN, ids[0], value))
    async with database.session() as db:
        assert not (await db.scalars(select(MissionEventRow).where(MissionEventRow.mission_id == mid))).all()
        page = await query_traces(db, cfg, TraceScope(sid, mid, rid), TraceQuery(action="search", query="周三"), exclude_id=ids[1])
        assert page.items[0]["observation_kind"] == "hypothesis"
        assert page.items[0]["verification"] == "unverified_candidate"
        from agent_workbench.api.delegations import _finding_read

        row = await db.scalar(select(DelegationCollaborationRow).where(DelegationCollaborationRow.delegation_id == ids[0]))
        public = _finding_read(row)
        assert public.observation_kind == "hypothesis" and not public.notify_main
    assert await service.findings(sid, rid) == []
    corrected = value.model_copy(update={"tool_call_id": "refutation", "summary": "新通知反驳周三可用，需要改判", "observation_kind": "refutation", "notify_main": True})
    await service.report(ids[0], corrected, collaboration_signature(TOKEN, ids[0], corrected))
    async with database.session() as db:
        events = (await db.scalars(select(MissionEventRow).where(MissionEventRow.mission_id == mid))).all()
        assert len(events) == 1 and events[0].kind == "worker_observation"
        summary = await mission_changes(db, await db.get(MissionRow, mid))
        assert summary["workers_by_state"]["working"] == 2
        assert summary["recent_shared_observations"][0]["kind"] == "refutation"
    with pytest.raises(ApiError):
        await service.report(ids[0], corrected.model_copy(update={"summary": "different"}), collaboration_signature(TOKEN, ids[0], corrected))


async def test_peer_message_identity_scope_and_replay(database, peers, monkeypatch):
    cfg, _sid, rid, _mid, ids, identities = peers
    service = CollaborationService(database, cfg)

    async def no_network(*args):
        pass

    monkeypatch.setattr(service, "reconcile_messages", no_network)
    value = WorkerPeerMessageRequest(**identities[ids[0]], tool_call_id="peer-message", target_delegation_id=ids[1], summary="请核对周三通知")
    bearer = collaboration_signature(TOKEN, ids[0], value)
    first = await service.send_peer(ids[0], value, bearer)
    assert first == await service.send_peer(ids[0], value, bearer)
    async with database.session() as db:
        rows = (await db.scalars(select(DelegationCollaborationRow).where(DelegationCollaborationRow.parent_run_id == rid))).all()
        assert len(rows) == 1
        assert rows[0].delegation_id == ids[1]
        assert rows[0].payload["source_delegation_id"] == str(ids[0])
        assert rows[0].delivery_status == "accepted"
    with pytest.raises(ApiError):
        await service.send_peer(ids[0], value.model_copy(update={"summary": "different"}), bearer)
    with pytest.raises(ApiError):
        await service.send_peer(ids[0], value.model_copy(update={"target_delegation_id": ids[0]}), bearer)
    async with database.transaction() as db:
        source = await db.get(AgentDelegationRow, ids[0])
        source.cancel_requested = True
    with pytest.raises(ApiError):
        await service.send_peer(ids[0], value, bearer)


async def test_main_changes_event_delivery_is_bounded_and_checkpoint_ids_do_not_starve(database, settings):
    from agent_workbench.domain.missions import claim_for_running_run, record_event
    from agent_workbench.persistence.tables import RunRow

    _sid, rid, mid, _ = await make_mission(database, settings)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, mid)
        for index in range(20):
            await record_event(db, mission, kind="worker_observation", event_id=uuid4(), payload={"summary": str(index)})
    async with database.transaction() as db:
        run = await db.get(RunRow, rid)
        first = await claim_for_running_run(db, run, set())
        assert len(first) == 16
        second = await claim_for_running_run(db, run, {str(row.id) for row in first} | {"invalid-checkpoint-id"})
        assert len(second) == 4
        assert not {r.id for r in first} & {r.id for r in second}
