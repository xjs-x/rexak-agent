"""Bounded global decision feedback derived from existing authoritative records."""

from sqlalchemy import func, select

from agent_workbench.evidence.redaction import redact_api_value
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    DelegationCollaborationRow,
    MissionEventRow,
    WorkItemRow,
)


async def mission_changes(db, mission) -> dict:
    async def counts(model):
        return dict((await db.execute(select(model.state, func.count()).where(
            model.mission_id == mission.id).group_by(model.state))).all())

    latest = (await db.execute(select(DelegationCollaborationRow, AgentDelegationRow.objective).join(
        AgentDelegationRow, AgentDelegationRow.id == DelegationCollaborationRow.delegation_id).where(
            AgentDelegationRow.mission_id == mission.id, DelegationCollaborationRow.direction == "finding").order_by(
                DelegationCollaborationRow.created_at.desc(), DelegationCollaborationRow.id.desc()).limit(5))).all()
    pending = await db.scalar(select(func.count()).select_from(MissionEventRow).where(
        MissionEventRow.mission_id == mission.id, MissionEventRow.delivered_at.is_(None)))
    return {"mission_id": str(mission.id), "status": mission.status, "main_state": mission.main_state,
        "previous_decision": {"run_id": str(mission.decision_run_id) if mission.decision_run_id else None,
            "reference": mission.decision_ref, "reason": str(redact_api_value(mission.decision_reason or ""))[:800]},
        "workers_by_state": await counts(AgentDelegationRow), "work_by_state": await counts(WorkItemRow),
        "pending_important_events": pending or 0,
        "recent_shared_observations": [{"event_id": str(row.id), "source_delegation_id": str(row.delegation_id),
            "work_item_id": row.payload.get("work_item_id"), "kind": row.payload.get("observation_kind", "candidate_finding"),
            "summary": str(redact_api_value(row.payload.get("summary", "")))[:400],
            "objective": str(redact_api_value(objective))[:160], "at": row.created_at.isoformat(),
            "verification": "unverified_candidate"} for row, objective in latest],
        "note": "状态计数不证明目标满足；反证/假设由来源提出，需回读原件并自主判断。Work Item completed 不表示结果已复核。"}
