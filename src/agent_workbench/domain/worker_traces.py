"""Read projections of existing Worker events, operations and immutable evidence.

No transcript copies or inferred facts. Artifact search examines bounded originals;
an empty page with next_cursor means more sources remain to be searched.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import (
    DateTime,
    String,
    and_,
    cast,
    column,
    literal,
    or_,
    select,
    table,
    text,
    union_all,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PGUUID

from agent_workbench.contracts.worker_traces import TracePage, TraceQuery
from agent_workbench.domain.worker_evidence import read_view, source_metadata, visible_evidence
from agent_workbench.evidence.artifacts import ArtifactError, ArtifactStore
from agent_workbench.evidence.redaction import redact_api_value
from agent_workbench.persistence.tables import AgentDelegationRow as Delegation
from agent_workbench.persistence.tables import ArtifactRow as Artifact
from agent_workbench.persistence.tables import DelegationCollaborationRow as Collaboration
from agent_workbench.persistence.tables import ToolOperationRow as Operation

MAX_SCAN_BYTES = 2 * 1024 * 1024
MAX_PAGE_CHARS = 24000


@dataclass(frozen=True)
class TraceScope:
    session_id: UUID
    mission_id: UUID | None
    run_id: UUID

    def conditions(self):
        return (Delegation.parent_session_id == self.session_id,
                Delegation.mission_id == self.mission_id if self.mission_id else
                Delegation.parent_run_id == self.run_id)


def _binding(scope: TraceScope, query: TraceQuery, exclude_id: UUID | None) -> str:
    value = [str(scope.session_id), str(scope.mission_id or scope.run_id), str(exclude_id),
             query.model_dump(mode="json", exclude={"cursor"})]
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _cursor(binding: str, at: datetime, key: str) -> str:
    return base64.urlsafe_b64encode(json.dumps([binding, at.isoformat(), key]).encode()).decode()


def _position(value: str | None, binding: str):
    if value is None:
        return None
    try:
        saved, at, key = json.loads(base64.urlsafe_b64decode(value))
        if saved != binding or not isinstance(key, str):
            raise ValueError("trace_cursor_scope_changed")
        stamp = datetime.fromisoformat(at)
        if stamp.tzinfo is None:
            raise ValueError("trace_cursor_time_invalid")
        return stamp, key
    except (ValueError, TypeError, binascii.Error) as exc:
        raise ValueError("invalid_trace_cursor") from exc


def _preview(value, detail: bool = False) -> str:
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    return str(redact_api_value(value))[:4000 if detail else 400]


async def query_traces(db, settings, scope: TraceScope, query: TraceQuery,
                       *, exclude_id: UUID | None = None) -> TracePage:
    """Caller authorizes scope; Worker additionally authenticates its live identity."""
    binding = _binding(scope, query, exclude_id)
    position = _position(query.cursor, binding)
    conditions = list(scope.conditions())
    scope_conditions = list(conditions)
    if exclude_id and query.action == "search":
        scope_conditions.append(Delegation.id != exclude_id)
    if query.delegation_id:
        conditions.append(Delegation.id == query.delegation_id)
    if query.work_item_id:
        conditions.append(Delegation.work_item_id == query.work_item_id)
    if exclude_id and query.action == "search":
        conditions.append(Delegation.id != exclude_id)
    if query.action == "list":
        if query.query:
            conditions.append(Delegation.objective.icontains(query.query, autoescape=True))
        if position:
            at, key = position
            conditions.append(or_(Delegation.created_at > at, and_(Delegation.created_at == at,
                              cast(Delegation.id, String) > key)))
        rows = list((await db.scalars(select(Delegation).where(*conditions).order_by(
            Delegation.created_at, Delegation.id).limit(query.limit + 1))).all())
        shown = rows[:query.limit]
        return TracePage(items=[{"delegation_id": str(row.id), "objective": _preview(row.objective),
            "state": row.state, "work_item_id": str(row.work_item_id) if row.work_item_id else None,
            "at": row.created_at.isoformat(), "result_artifact_id": str(row.result_artifact_id) if row.result_artifact_id else None,
            "source": "agent_delegations", "verification": "execution_state_not_goal_satisfaction"} for row in shown],
            has_more=len(rows) > query.limit,
            next_cursor=_cursor(binding, shown[-1].created_at, str(shown[-1].id)) if len(rows) > query.limit else None,
            search_scope="worker_objectives", coverage={"includes_legacy_without_events": True})
    if query.action == "get" and not query.delegation_id:
        raise ValueError("get_worker_trace_requires_delegation_id")
    if query.action == "search" and not query.query.strip():
        raise ValueError("search_worker_traces_requires_query")

    # Common identity columns let pagination traverse all sources without an offset.
    identity = [Delegation.id.label("delegation_id"), Delegation.work_item_id,
                Delegation.objective.label("objective")]
    operation_join = Operation.__table__.join(Delegation, and_(
        Operation.execution_context["agent_delegation_id"].astext == cast(Delegation.id, String),
        Operation.session_id == Delegation.parent_session_id))
    operation = select(*identity, (literal("operation:") + cast(Operation.operation_id, String)).label("step_ref"),
        Operation.created_at.label("at"), literal("operation").label("source"),
        Operation.tool_name.label("body"), Operation.operation_id, Operation.status.label("status"),
        literal(None, type_=PGUUID(as_uuid=True)).label("artifact_id")).select_from(operation_join).where(*conditions)
    if query.query:
        operation = operation.where(or_(Operation.tool_name.icontains(query.query, autoescape=True),
            Operation.status.icontains(query.query, autoescape=True), Delegation.objective.icontains(query.query, autoescape=True)))
    statements = [operation]
    has_events = bool(await db.scalar(text("SELECT to_regclass('ultra_worker.visible_events') IS NOT NULL")))
    if has_events:
        events = table("visible_events", column("request_id", PGUUID(as_uuid=True)), column("sequence"),
            column("role", String), column("phase", String), column("message", JSONB), column("created_at", DateTime(timezone=True)), schema="ultra_worker")
        event = select(*identity, (literal("event:") + cast(events.c.request_id, String) + literal(":") + cast(events.c.sequence, String)).label("step_ref"),
            events.c.created_at.label("at"), literal("visible_event").label("source"),
            cast(events.c.message, String).label("body"), literal(None, type_=PGUUID(as_uuid=True)).label("operation_id"),
            (events.c.role + literal(":") + events.c.phase).label("status"), literal(None, type_=PGUUID(as_uuid=True)).label("artifact_id")).select_from(
                events.join(Delegation, events.c.request_id == Delegation.id)).where(*conditions,
                    events.c.role.in_(["user", "assistant", "toolResult", "tool_execution"]))
        if query.query:
            event = event.where(or_(cast(events.c.message, String).icontains(query.query, autoescape=True),
                                   Delegation.objective.icontains(query.query, autoescape=True)))
        statements.append(event)
    artifact = select(*identity, (literal("artifact:") + cast(Artifact.id, String)).label("step_ref"),
        Artifact.captured_at.label("at"), literal("artifact").label("source"), Artifact.summary.label("body"),
        Operation.operation_id, Operation.status.label("status"), Artifact.id.label("artifact_id")).select_from(
            operation_join.join(Artifact, Artifact.source_operation_id == Operation.operation_id)).where(
                *conditions, *visible_evidence(scope.session_id))
    if not query.search_artifacts and query.query:
        artifact = artifact.where(Artifact.summary.icontains(query.query, autoescape=True))
    statements.append(artifact)
    # Current Worker archives long assistant text as pi-visible:<request>:<seq>
    # artifacts without an Operation. Search those originals too, without copying them.
    archived = select(*identity, (literal("artifact:") + cast(Artifact.id, String)).label("step_ref"),
        Artifact.captured_at.label("at"), literal("artifact").label("source"), Artifact.summary.label("body"),
        literal(None, type_=PGUUID(as_uuid=True)).label("operation_id"), literal("model_output").label("status"),
        Artifact.id.label("artifact_id")).select_from(Artifact.__table__.join(Delegation,
            Artifact.captured_by_identity.like(literal("pi-visible:") + cast(Delegation.id, String) + literal(":%")))).where(
                *conditions, *visible_evidence(scope.session_id))
    if not query.search_artifacts and query.query:
        archived = archived.where(Artifact.summary.icontains(query.query, autoescape=True))
    statements.append(archived)
    shared = select(*identity, (literal("collaboration:") + cast(Collaboration.id, String)).label("step_ref"),
        Collaboration.created_at.label("at"), literal("collaboration").label("source"),
        cast(Collaboration.payload, String).label("body"), literal(None, type_=PGUUID(as_uuid=True)).label("operation_id"),
        Collaboration.delivery_status.label("status"), literal(None, type_=PGUUID(as_uuid=True)).label("artifact_id")).select_from(
            Collaboration.__table__.join(Delegation, Collaboration.delegation_id == Delegation.id)).where(*scope_conditions)
    if query.delegation_id:
        shared = shared.where(or_(Delegation.id == query.delegation_id,
            Collaboration.payload["execution_delegation_id"].astext == str(query.delegation_id)))
    if query.work_item_id:
        from sqlalchemy import func

        shared = shared.where(func.coalesce(Collaboration.payload["work_item_id"].astext,
            cast(Delegation.work_item_id, String)) == str(query.work_item_id))
    if query.query:
        shared = shared.where(cast(Collaboration.payload, String).icontains(query.query, autoescape=True))
    statements.append(shared)
    combined = union_all(*statements).subquery()
    stmt = select(combined)
    if query.step_refs:
        stmt = stmt.where(combined.c.step_ref.in_(query.step_refs))
    if position:
        at, key = position
        stmt = stmt.where(or_(combined.c.at > at, and_(combined.c.at == at, combined.c.step_ref > key)))
    rows = (await db.execute(stmt.order_by(combined.c.at, combined.c.step_ref).limit(query.limit + 1))).mappings().all()
    items, skipped, scanned, size = [], [], 0, 0
    shown = []
    store = ArtifactStore(settings)
    for row in rows[:query.limit]:
        shown.append(row)
        item: dict[str, Any] = {key: str(row[key]) if row[key] is not None else None for key in
                ("step_ref", "delegation_id", "work_item_id", "operation_id", "artifact_id", "source", "status")}
        item.update(at=row["at"].isoformat(), objective=_preview(row["objective"]),
                    verification="unverified_process_record", summary=_preview(row["body"]),
                    truncated=row["source"] == "visible_event", artifact_refs=[])
        if row["source"] == "collaboration":
            record = json.loads(row["body"])
            item["summary"] = _preview(record.get("summary") or record.get("message") or "")
            item["observation_kind"] = record.get("observation_kind")
            item["work_item_id"] = record.get("work_item_id") or item["work_item_id"]
            item["execution_delegation_id"] = record.get("execution_delegation_id")
            item["source_delegation_id"] = record.get("source_delegation_id") or str(row["delegation_id"])
            item["verification"] = record.get("verification", "unverified_peer_message")
            item["evidence_refs"] = list(dict.fromkeys(
                ref["artifact_id"] for field in ("evidence_reads", "output_refs", "context_sources")
                for ref in record.get(field, [])))[:16]
        if row["operation_id"]:
            refs = (await db.scalars(select(Artifact).where(*visible_evidence(scope.session_id),
                Artifact.source_operation_id == row["operation_id"]).order_by(Artifact.id).limit(8))).all()
            item["artifact_refs"] = [source_metadata(ref) for ref in refs]
        if row["source"] == "visible_event" and query.include_detail:
            item["detail"] = _preview(row["body"], True)
            item["detail_scope"] = "bounded_visible_event_not_original_output"
        if row["artifact_id"]:
            original = await db.get(Artifact, row["artifact_id"])
            assert original is not None
            if original.availability != "available":
                skipped.append({"step_ref": row["step_ref"], "reason": "artifact_unavailable"})
                continue
            if query.query and query.search_artifacts:
                if scanned + original.byte_size > MAX_SCAN_BYTES:
                    skipped.append({"step_ref": row["step_ref"], "reason": "artifact_scan_byte_budget"})
                    continue
                scanned += original.byte_size
                try:
                    # read_view verifies original hash/UTF-8 and redacts before matching.
                    view = await asyncio.to_thread(read_view, store, original, 0, MAX_SCAN_BYTES)
                except (ValueError, UnicodeDecodeError, ArtifactError, OSError) as exc:
                    skipped.append({"step_ref": row["step_ref"], "reason": type(exc).__name__})
                    continue
                match = view["text"].casefold().find(query.query.casefold())
                if match < 0:
                    continue
                item["summary"] = view["text"][max(0, match - 100):match + 300]
                item["matched_in"] = "verified_redacted_artifact"
                item["sha256"] = original.sha256
                item["truncated"] = original.truncated
                item["read_with"] = {"tool": "read_evidence", "artifact_id": str(original.id)}
        encoded_size = len(json.dumps(item, ensure_ascii=False))
        if size + encoded_size > MAX_PAGE_CHARS:
            # Leave this candidate for the next page instead of silently dropping it.
            shown.pop()
            break
        size += encoded_size
        items.append(item)
    has_more = len(rows) > len(shown)
    return TracePage(items=items, has_more=has_more,
        next_cursor=_cursor(binding, shown[-1]["at"], shown[-1]["step_ref"]) if has_more and shown else None,
        search_scope="visible_events_operations_and_bounded_artifact_text" if query.search_artifacts else "visible_events_and_metadata",
        coverage={"visible_events_available": has_events, "artifact_bytes_scanned": scanned,
                  "skipped_sources": skipped, "candidates_examined": len(shown),
                  "full_history_guaranteed": False, "detail_requires_evidence_read": True})
