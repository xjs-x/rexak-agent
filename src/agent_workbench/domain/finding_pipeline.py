"""成果整理的领域编排；唯一写入实现仍是 FindingService / VerificationService。"""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from agent_workbench.config.settings import Settings
from agent_workbench.contracts.delegation import WorkerResult
from agent_workbench.contracts.enums import ErrorCode, FindingStatus
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.finding_pipeline import EvidenceReview, FindingDraft
from agent_workbench.domain.exploration_lock import lock_exploration
from agent_workbench.domain.findings import FindingService, VerificationService, finding_summary
from agent_workbench.domain.worker_evidence import (
    source_metadata,
    validate_result_evidence,
    verified_source,
    visible_evidence,
)
from agent_workbench.domain.worker_tools import validate_output_refs
from agent_workbench.evidence.artifacts import ArtifactError, ArtifactStore
from agent_workbench.evidence.redaction import redact_api_value
from agent_workbench.persistence.repositories import ArtifactRepository
from agent_workbench.persistence.tables import (
    AgentDelegationRow,
    ArtifactRow,
    AssetRow,
    DelegationCollaborationRow,
    FindingRow,
    IdentityRow,
    ToolJobRow,
    ToolOperationRow,
)


def fail(message: str, code: ErrorCode = ErrorCode.CONFLICT) -> ApiError:
    return ApiError(code, message)


async def finding_in_session(db: AsyncSession, session_id: UUID, finding_id: UUID) -> FindingRow:
    row = await FindingService(db).get(finding_id)
    if row is None or row.session_id != session_id:
        raise fail("Finding 不属于当前 Session", ErrorCode.NOT_FOUND)
    return row


async def evidence_in_session(
    db: AsyncSession,
    store: ArtifactStore,
    session_id: UUID,
    artifact_id: UUID,
) -> tuple[ArtifactRow, bytes]:
    row = await db.scalar(
        select(ArtifactRow).where(ArtifactRow.id == artifact_id, *visible_evidence(session_id))
    )
    if row is None or row.availability != "available":
        raise fail(f"证据不属于当前 Session 或不可用：{artifact_id}")
    try:
        raw = verified_source(store, row)
    except (ArtifactError, OSError, ValueError) as exc:
        raise fail(f"证据原件缺失、过大或哈希不符：{artifact_id}") from exc
    return row, raw


async def worker_source(
    db: AsyncSession,
    settings: Settings,
    session_id: UUID,
    event_id: UUID,
    *,
    mission_id: UUID | None = None,
) -> dict[str, Any]:
    """回读历史候选，不依赖 Worker 仍在运行，也不重放它的测试。"""
    event = await db.get(DelegationCollaborationRow, event_id)
    host = await db.get(AgentDelegationRow, event.delegation_id) if event else None
    if (
        not event
        or not host
        or host.parent_session_id != session_id
        or (mission_id is not None and host.mission_id != mission_id)
    ):
        raise fail("Worker 候选不属于当前 Session/Mission", ErrorCode.NOT_FOUND)
    payload = event.payload
    if event.direction != "finding" or payload.get("observation_kind"):
        raise fail("普通观察、假设和反证不能作为 report_finding 候选转化")
    attribution = await db.get(
        AgentDelegationRow, UUID(payload.get("execution_delegation_id") or str(host.id))
    )
    if (
        not attribution
        or attribution.parent_session_id != session_id
        or attribution.parent_run_id != host.parent_run_id
        or attribution.mission_id != host.mission_id
        or str(attribution.work_item_id or "") != str(payload.get("work_item_id") or "")
        or str(host.context_id) != payload.get("context_id")
        or host.worker_id != payload.get("worker_id")
        or host.a2a_task_id != payload.get("task_id")
    ):
        raise fail("Worker 候选的执行身份或工作归属不匹配")
    result = WorkerResult(
        task_id=payload["task_id"],
        status="completed",
        summary=payload["summary"],
        observations=[],
        evidence_refs=[r["artifact_id"] for r in payload.get("evidence_reads", [])],
        evidence_reads=payload.get("evidence_reads", []),
        output_refs=payload.get("output_refs", []),
        unresolved_questions=[],
        suggested_next_steps=[],
    )
    if not await validate_result_evidence(
        db, settings, host, result
    ) or not await validate_output_refs(db, settings, attribution, result):
        raise fail("Worker 候选的原始读取收据或执行输出引用无法校验")
    refs = list(
        dict.fromkeys(
            [*result.evidence_refs, *[str(ref.artifact_id) for ref in result.output_refs]]
        )
    )
    artifacts = []
    for ref in refs:
        artifact, _ = await evidence_in_session(db, ArtifactStore(settings), session_id, UUID(ref))
        artifacts.append(source_metadata(artifact))
    return {
        "event_id": str(event.id),
        "delegation_id": str(host.id),
        "execution_delegation_id": str(attribution.id),
        "attempt_id": str(attribution.id),
        "work_item_id": str(attribution.work_item_id) if attribution.work_item_id else None,
        "mission_id": str(host.mission_id) if host.mission_id else None,
        "parent_run_id": str(host.parent_run_id),
        "worker_id": payload["worker_id"],
        "context_id": payload["context_id"],
        "task_id": payload["task_id"],
        "summary": payload["summary"],
        "background": payload.get("background", ""),
        "evidence_refs": refs,
        "artifacts": artifacts,
        "evidence_reads": payload.get("evidence_reads", []),
        "output_refs": payload.get("output_refs", []),
        "verification": "unverified_candidate",
        "created_at": event.created_at.isoformat(),
    }


async def record_candidate(
    db: AsyncSession,
    settings: Settings,
    *,
    session_id: UUID,
    mission_id: UUID | None,
    draft: FindingDraft,
    finding_id: UUID | None = None,
    expected_revision: int | None = None,
    source_event_ids: list[UUID] | None = None,
    logical_key: str | None = None,
) -> dict[str, Any]:
    await lock_exploration(db, session_id)
    sources = [
        await worker_source(db, settings, session_id, event_id)
        for event_id in dict.fromkeys(source_event_ids or [])
    ]
    # 同一候选只有一个正式归属；Main 可显式把多个 Worker 的候选关联到该 Finding。
    linked_ids: set[UUID] = set()
    for source in sources:
        linked_ids.update(
            (
                await db.scalars(
                    select(FindingRow.id).where(
                        FindingRow.session_id == session_id,
                        FindingRow.applicability.contains(
                            {"src": {"sources": [{"event_id": source["event_id"]}]}}
                        ),
                    )
                )
            ).all()
        )
    if len(linked_ids) > 1 or (finding_id and linked_ids and linked_ids != {finding_id}):
        raise fail("候选已经关联到其他 Finding；请查询现有成果，不自动合并不同成果")
    if finding_id is None and linked_ids:
        finding_id = next(iter(linked_ids))
    supplied = draft.model_dump(mode="json", exclude_unset=True, exclude_none=True)
    for field, table in (("asset_id", AssetRow), ("identity_id", IdentityRow)):
        identifier = getattr(draft, field)
        if identifier:
            entity = await db.get(table, identifier)
            if entity is None or entity.session_id != session_id:
                raise fail(f"{field} 不属于当前 Session")
    for related_id in draft.related_finding_ids or []:
        await finding_in_session(db, session_id, related_id)
    # 显式逻辑 key 仍按资产、身份、入口及前置条件隔离；无 key 使用完整内容指纹。
    anchors = {
        key: supplied.get(key)
        for key in (
            "asset_id",
            "identity_id",
            "affected_asset",
            "entry",
            "category",
            "preconditions",
        )
    }
    identity = (
        {"mission_id": str(mission_id), "key": logical_key, "anchors": anchors}
        if logical_key
        else {
            "finding": supplied,
            "source_event_ids": sorted(source["event_id"] for source in sources),
        }
    )
    dedup_key = hashlib.sha256(
        json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
    # 没有资产/入口/证据的早期条目不能只凭标题合并；ToolCall 重放由 OperationRegistry 去重。
    can_dedupe = bool(
        logical_key
        or sources
        or draft.evidence
        or draft.asset_id
        or (draft.affected_asset and draft.entry)
    )
    if finding_id is None and can_dedupe:
        finding_id = await db.scalar(
            select(FindingRow.id).where(
                FindingRow.session_id == session_id,
                FindingRow.applicability["src"]["dedup_key"].astext == dedup_key,
            )
        )
    row = await finding_in_session(db, session_id, finding_id) if finding_id else None
    if row and row.status != "candidate":
        # 已转换的相同 Worker 候选可以安全回读；修改已确认事实仍必须新建候选。
        if linked_ids:
            return {
                **finding_summary(row),
                "created": False,
                "content_changed": False,
                "note": "该 Worker 候选已经关联到现有成果；本次没有改写已确认事实。",
            }
        raise fail("record_finding 只创建或修订 candidate；已确认事实不能原地扩大")
    if row and expected_revision is not None and row.revision != expected_revision:
        raise fail(f"Finding 已更新到第 {row.revision} 版；请重新读取后修订")
    if not row and not (draft.title or "").strip():
        raise fail("创建 candidate 需要标题", ErrorCode.VALIDATION_FAILED)
    src = dict((row.applicability or {}).get("src") or {}) if row else {}
    src.setdefault("dedup_key", dedup_key)
    src.setdefault("mission_id", str(mission_id) if mission_id else None)
    src.update(
        {
            k: v
            for k, v in supplied.items()
            if k
            not in {
                "title",
                "category",
                "description",
                "impact",
                "asset_id",
                "identity_id",
                "evidence",
            }
        }
    )
    src.setdefault("impact_scope", "unknown")
    source_map = {item["event_id"]: item for item in src.get("sources", [])}
    source_map.update(
        {
            source["event_id"]: {
                key: value
                for key, value in source.items()
                if key not in {"summary", "background", "artifacts"}
            }
            for source in sources
        }
    )
    src["sources"] = list(source_map.values())
    bindings: dict[tuple[str, str], dict[str, Any]] = {
        (str(item["artifact_id"]), str(item["role"])): item for item in src.get("evidence", [])
    }
    for item in draft.evidence or []:
        bindings[(str(item.artifact_id), item.role)] = item.model_dump(mode="json")
    for source in sources:
        for ref in source["evidence_refs"]:
            if not any(key[0] == ref for key in bindings):
                bindings[(ref, "supporting")] = {
                    "artifact_id": ref,
                    "role": "supporting",
                    "note": "Worker 候选原始证据",
                }
    src["evidence"] = list(bindings.values())
    refs: list[str] = list(
        dict.fromkeys([*(row.evidence_refs or [] if row else []), *[key[0] for key in bindings]])
    )
    store = ArtifactStore(settings)
    for ref in refs:
        await evidence_in_session(db, store, session_id, UUID(ref))
    result = await FindingService(db).upsert_weakness(
        session_id=session_id,
        weakness_id=row.id if row else None,
        expected_revision=expected_revision,
        title=draft.title,
        description=draft.description,
        category=str(draft.category) if draft.category else None,
        asset_id=draft.asset_id,
        identity_id=draft.identity_id,
        impact=draft.impact,
        applicability={**(row.applicability or {} if row else {}), "src": src},
        evidence_refs=refs,
    )
    stored = await finding_in_session(db, session_id, result.weakness_id)
    if result.content_changed and not result.created:
        stored.verification_id = None  # 旧复核仍保留在 VerificationRow，但不代表新修订。
    await ArtifactRepository(db).protect([UUID(ref) for ref in refs])
    await db.flush()
    return {
        **finding_summary(stored),
        "created": result.created,
        "content_changed": result.content_changed,
    }


async def finding_detail(db: AsyncSession, session_id: UUID, finding_id: UUID) -> dict[str, Any]:
    row = await finding_in_session(db, session_id, finding_id)
    artifacts = []
    for ref in row.evidence_refs or []:
        artifact = await db.scalar(
            select(ArtifactRow).where(ArtifactRow.id == UUID(ref), *visible_evidence(session_id))
        )
        if artifact:
            artifacts.append(source_metadata(artifact))
    reviews = await VerificationService(db).list_for_finding(row.id)
    return redact_api_value(
        {
            **finding_summary(row),
            "id": str(row.id),
            "description": row.description,
            "asset_id": str(row.asset_id) if row.asset_id else None,
            "identity_id": str(row.identity_id) if row.identity_id else None,
            "applicability": row.applicability,
            "content_hash": row.content_hash,
            "artifacts": artifacts,
            "verifications": [
                {
                    "id": str(v.id),
                    "conclusion": v.conclusion,
                    "method_version": v.method_version,
                    "performed_by": v.performed_by,
                    "tested_conditions": v.tested_conditions,
                    "limitations": v.limitations,
                    "input_evidence_refs": v.input_evidence_refs,
                    "recheck_evidence_refs": v.recheck_evidence_refs,
                    "created_at": v.created_at.isoformat(),
                }
                for v in reviews
            ],
        }
    )


async def query_results(
    db: AsyncSession,
    settings: Settings,
    *,
    session_id: UUID,
    mission_id: UUID | None,
    action: str = "list",
    identifier: UUID | None = None,
    query: str = "",
    status: str | None = None,
    offset: int = 0,
    limit: int = 20,
    unconverted_only: bool = True,
) -> dict[str, Any]:
    if action == "get":
        if identifier is None:
            raise fail("get 需要 Finding ID", ErrorCode.VALIDATION_FAILED)
        return await finding_detail(db, session_id, identifier)
    if action == "worker_candidate":
        if identifier is None:
            raise fail("worker_candidate 需要事件 ID", ErrorCode.VALIDATION_FAILED)
        return await worker_source(db, settings, session_id, identifier, mission_id=mission_id)
    if action == "worker_candidates":
        stmt = (
            select(DelegationCollaborationRow)
            .join(
                AgentDelegationRow,
                AgentDelegationRow.id == DelegationCollaborationRow.delegation_id,
            )
            .where(
                AgentDelegationRow.parent_session_id == session_id,
                DelegationCollaborationRow.direction == "finding",
                DelegationCollaborationRow.payload["observation_kind"].astext.is_(None),
            )
        )
        if mission_id:
            stmt = stmt.where(AgentDelegationRow.mission_id == mission_id)
        if unconverted_only:
            # jsonb_array_elements avoids loading or truncating the complete candidate set before paging.
            from sqlalchemy import text

            stmt = stmt.where(
                text(
                    "NOT EXISTS (SELECT 1 FROM app.findings f, "
                    "jsonb_array_elements(COALESCE(f.applicability->'src'->'sources', '[]'::jsonb)) s "
                    "WHERE f.session_id = agent_delegations.parent_session_id "
                    "AND s->>'event_id' = CAST(delegation_collaboration.id AS text))"
                )
            )
        rows = list(
            (
                await db.scalars(
                    stmt.order_by(
                        DelegationCollaborationRow.created_at, DelegationCollaborationRow.id
                    )
                    .offset(offset)
                    .limit(limit + 1)
                )
            ).all()
        )
        return {
            "worker_candidates": [
                {
                    "event_id": str(r.id),
                    "delegation_id": str(r.delegation_id),
                    "summary": r.payload.get("summary"),
                    "work_item_id": r.payload.get("work_item_id"),
                    "verification": "unverified_candidate",
                }
                for r in rows[:limit]
            ],
            "next_offset": offset + limit if len(rows) > limit else None,
        }
    stmt = select(FindingRow).where(FindingRow.session_id == session_id)
    if mission_id:
        stmt = stmt.where(FindingRow.applicability["src"]["mission_id"].astext == str(mission_id))
    if status:
        stmt = stmt.where(FindingRow.status == status)
    if query:
        stmt = stmt.where(
            or_(
                FindingRow.title.icontains(query, autoescape=True),
                FindingRow.description.icontains(query, autoescape=True),
                FindingRow.applicability["src"]["entry"].astext.icontains(query, autoescape=True),
                FindingRow.applicability["src"]["affected_asset"].astext.icontains(
                    query, autoescape=True
                ),
            )
        )
    rows = list(
        (
            await db.scalars(
                stmt.order_by(FindingRow.created_at, FindingRow.id).offset(offset).limit(limit + 1)
            )
        ).all()
    )
    return {
        "findings": [finding_summary(r) for r in rows[:limit]],
        "next_offset": offset + limit if len(rows) > limit else None,
    }


def _json_value(raw: bytes, pointer: str) -> Any:
    value = json.loads(raw.decode("utf-8"))
    if pointer and not pointer.startswith("/"):
        raise ValueError("JSON pointer 必须为空或以 / 开头")
    for token in pointer.split("/")[1:] if pointer else []:
        key = token.replace("~1", "/").replace("~0", "~")
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


async def review_finding(
    db: AsyncSession,
    settings: Settings,
    *,
    session_id: UUID,
    finding_id: UUID,
    review: EvidenceReview,
) -> dict[str, Any]:
    await lock_exploration(db, session_id)
    finding = await finding_in_session(db, session_id, finding_id)
    if finding.status != "candidate" or finding.revision != review.expected_revision:
        raise fail("复核仅适用于当前修订的 candidate；请重新读取成果")
    src = (finding.applicability or {}).get("src") or {}
    bindings = {(e["artifact_id"], e["role"]) for e in src.get("evidence", [])}
    evaluated: list[dict[str, Any]] = []
    origins: dict[str, Any] = {}
    for assertion in review.assertions:
        ref = str(assertion.artifact_id)
        if ref not in finding.evidence_refs or (ref, assertion.role) not in bindings:
            raise fail("断言必须使用当前 Finding 已关联的证据及角色")
        artifact, raw = await evidence_in_session(
            db, ArtifactStore(settings), session_id, assertion.artifact_id
        )
        operation = (
            await db.get(ToolOperationRow, artifact.source_operation_id)
            if artifact.source_operation_id
            else None
        )
        job = await db.get(ToolJobRow, operation.job_id) if operation and operation.job_id else None
        # 文档、模型存档、文件写入与协作消息可以支持候选，不能冒充实际测试。
        if (
            artifact.truncated
            or not operation
            or operation.session_id != session_id
            or operation.status != "succeeded"
            or not job
            or job.operation_id != operation.operation_id
            or job.state not in {"succeeded", "exited"}
            or (
                operation.tool_name
                not in {
                    "http_request",
                    "run_command",
                    "run_script",
                    "run_skill_script",
                    "run_execution_template",
                    "browser_navigate",
                    "browser_snapshot",
                    "browser_text",
                    "browser_click",
                    "browser_fill",
                    "bash",
                    "pi.bash",
                }
                and not operation.tool_name.startswith("pi.bash.")
            )
        ):
            raise fail("确认断言需要完整、成功且有执行台账的真实测试原件")
        if ref not in (operation.result_artifact_ids or []) and not any(
            r.get("artifact_id") == ref
            for r in (operation.result_snapshot or {}).get("output_refs", [])
        ):
            raise fail("工件不在来源 Operation 的真实输出引用中")
        context = operation.execution_context or {}
        delegation_id = context.get("agent_delegation_id")
        if delegation_id:
            delegation = await db.get(AgentDelegationRow, UUID(delegation_id))
            if (
                not delegation
                or delegation.parent_session_id != session_id
                or delegation.parent_run_id != operation.run_id
                or str(delegation.context_id) != context.get("context_id")
                or delegation.worker_id != context.get("worker_id")
                or (
                    delegation.work_item_id is not None
                    and str(delegation.work_item_id) != context.get("work_item_id")
                )
            ):
                raise fail("证据的 Worker 执行身份不匹配")
        origins[ref] = {
            **source_metadata(artifact),
            "tool_name": operation.tool_name,
            "operation_id": str(operation.operation_id),
            "run_id": str(operation.run_id),
            "job_id": str(job.job_id),
            "executor_id": job.executor_id,
            "identity_id": str(operation.identity_id) if operation.identity_id else None,
            "captured_by_identity": artifact.captured_by_identity,
            "execution_context": context,
        }
        try:
            if assertion.predicate == "json_equals":
                actual = _json_value(raw, assertion.pointer)
                matched = type(actual) is type(assertion.expected) and actual == assertion.expected
            else:
                matched = (
                    isinstance(assertion.expected, str)
                    and bool(assertion.expected)
                    and assertion.expected in raw.decode("utf-8")
                )
        except (UnicodeDecodeError, ValueError, KeyError, IndexError, TypeError):
            matched = False
        evaluated.append({**assertion.model_dump(mode="json"), "matched": matched})
    gaps = []
    if not evaluated or not all(item["matched"] for item in evaluated):
        gaps.append("没有断言或存在不满足的原件断言")
    roles = {item["role"] for item in evaluated if item["matched"]}
    if "proof" not in roles or not roles.intersection({"baseline", "control"}):
        gaps.append("缺少可核对的 proof 及 baseline/control；仅执行成功不能确认业务漏洞")

    def fact_key(item: dict[str, Any]) -> str:
        return json.dumps(
            {key: item[key] for key in ("artifact_id", "predicate", "pointer", "expected")},
            sort_keys=True,
        )

    proof_facts = {fact_key(item) for item in evaluated if item["role"] == "proof"}
    comparison_facts = {
        fact_key(item) for item in evaluated if item["role"] in {"baseline", "control"}
    }
    if proof_facts and comparison_facts and not proof_facts - comparison_facts:
        gaps.append("同一个断言重复贴 proof/control 标签不能充当业务差异证明")
    for field in (
        "affected_asset",
        "entry",
        "expected_behavior",
        "observed_behavior",
        "supported_impact",
    ):
        if not src.get(field):
            gaps.append(f"未记录 {field}")
    operations = {item["operation_id"] for item in origins.values()}
    rechecks = {str(item) for item in review.recheck_operation_ids}
    if review.mode == "independent_retest" and (not rechecks or not rechecks < operations):
        gaps.append("独立复测必须引用不同于初次观察的真实 Operation")
    if review.mode == "evidence_review" and rechecks:
        raise fail("证据复查不能声称发生了独立复测")
    confirmed = review.request_confirmation and not gaps
    conditions = {
        "mode": review.mode,
        "finding_revision": finding.revision,
        "finding_content_hash": finding.content_hash,
        "assertions": evaluated,
        "sources": list(origins.values()),
        "model_interpretation": review.interpretation,
        "reported_test_conditions": review.test_conditions,
        "supported_conclusion": src.get("supported_impact") if confirmed else None,
        "confirmation_requested": review.request_confirmation,
        "gaps": gaps,
    }
    limitations = review.limitations + "；仅核验列出的原件断言，不证明未列出的影响或测试条件。"
    verification = await VerificationService(db).record(
        finding_id=finding.id,
        method_version="src-evidence-review-v1",
        conclusion=FindingStatus.CONFIRMED if confirmed else FindingStatus.INCONCLUSIVE,
        input_evidence_refs=[
            ref for ref, item in origins.items() if item["operation_id"] not in rechecks
        ],
        recheck_evidence_refs=[
            ref for ref, item in origins.items() if item["operation_id"] in rechecks
        ],
        tested_conditions=conditions,
        limitations=limitations,
        performed_by="code",
    )
    if not confirmed:
        finding.status = "candidate"
    await ArtifactRepository(db).protect([UUID(ref) for ref in origins])
    await db.flush()
    return {
        "finding_id": str(finding.id),
        "revision": finding.revision,
        "status": finding.status,
        "verification_id": str(verification.id),
        "mode": review.mode,
        "assertions": evaluated,
        "gaps": gaps,
        "limitations": limitations,
    }
