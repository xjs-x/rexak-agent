"""真实 PostgreSQL、CAS、生产工具及官方图的 SRC 成果闭环。"""

import json
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import StructuredTool
from pydantic import ValidationError
from sqlalchemy import func, select

from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.finding_pipeline import EvidenceReview, FindingDraft
from agent_workbench.domain.finding_pipeline import (
    query_results,
    record_candidate,
    review_finding,
    worker_source,
)
from agent_workbench.domain.reports import create_report_snapshot
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.persistence.repositories import ArtifactRepository
from agent_workbench.persistence.tables import (
    ArtifactRow,
    FindingRow,
    ReportVersionRow,
    ToolJobRow,
    ToolOperationRow,
    VerificationRow,
)
from agent_workbench.tools.findings import (
    FINDING_TOOLS,
    generate_report,
    query_findings,
    record_finding,
    write_result,
)
from agent_workbench.tools.registry import build_tools, default_selection
from tests.integration.test_request_budget import context_for
from tests.integration.test_weakness_closure import SteppedModel
from tests.integration.test_worker_evidence import evidence_case  # noqa: F401

pytestmark = pytest.mark.integration


async def setup_case(database, unique_name):
    context = await context_for(database, unique_name)
    box = context.toolbox
    box.settings = box.settings.model_copy(update={"owner_id": "budget-test"})
    box.artifacts = ArtifactStore(box.settings)
    box.policy_revision = box.scope_revision = 1
    return context, box


async def execution_evidence(
    database, box, raw=None, *, status="succeeded", tool="run_script", truncated=False
):
    operation_id, job_id = uuid4(), uuid4()
    stored = box.artifacts.write_bytes(
        raw
        or json.dumps(
            {
                "owner": "bob",
                "actor": "alice",
                "expected": "denied",
                "actual": "allowed",
                "private_record": "BOB-SYNTHETIC",
            }
        ).encode(),
        media_type="text/plain",
    )
    async with database.transaction() as db:
        artifact = await ArtifactRepository(db).create(
            sha256=stored.sha256,
            byte_size=stored.byte_size,
            media_type=stored.media_type,
            relative_key=stored.relative_key,
            session_id=box.session_id,
            source_operation_id=operation_id,
            sensitivity="internal",
            availability="available",
            captured_at=stored.captured_at,
            captured_by_identity="synthetic-local",
            truncated=truncated,
        )
        db.add(
            ToolOperationRow(
                operation_id=operation_id,
                session_id=box.session_id,
                run_id=box.run_id,
                tool_call_id=str(operation_id),
                tool_name=tool,
                request_digest="a" * 64,
                effect_class="read_only",
                status=status,
                job_id=job_id,
                result_artifact_ids=[str(artifact.id)],
            )
        )
        db.add(
            ToolJobRow(
                job_id=job_id, operation_id=operation_id, executor_id="local-fixture", state=status
            )
        )
    return artifact.id, operation_id


def draft_for(ref, **updates):
    return FindingDraft.model_validate(
        {
            "title": "订单读取缺少归属校验",
            "category": "access_control",
            "affected_asset": "local-synthetic-orders",
            "entry": "https://app.example.test/api/orders/bob-1",
            "expected_behavior": "alice 不可读取 bob 的私有记录",
            "observed_behavior": "alice 得到了 bob 的私有记录",
            "supported_impact": "本地合成订单的一条跨身份记录读取",
            "potential_impact": "其他订单未测试",
            "impact_scope": "partially_proven",
            "preconditions": ["合成 alice 会话"],
            "steps": ["运行本地合成订单脚本", "比较归属与读取结果"],
            "evidence": [
                {"artifact_id": str(ref), "role": "baseline", "note": "预期拒绝"},
                {"artifact_id": str(ref), "role": "proof", "note": "原件中实际越权读取"},
            ],
            **updates,
        }
    )


def review_for(ref, revision=1, **updates):
    return EvidenceReview.model_validate(
        {
            "expected_revision": revision,
            "interpretation": "预期拒绝而实际允许",
            "test_conditions": "仅测试合成 alice 对 bob-1 的读取",
            "limitations": "不外推其他对象和真实系统",
            "request_confirmation": True,
            "assertions": [
                {
                    "artifact_id": str(ref),
                    "role": "baseline",
                    "predicate": "json_equals",
                    "pointer": "/expected",
                    "expected": "denied",
                    "rationale": "合成策略明确预期拒绝",
                },
                {
                    "artifact_id": str(ref),
                    "role": "proof",
                    "predicate": "json_equals",
                    "pointer": "/private_record",
                    "expected": "BOB-SYNTHETIC",
                    "rationale": "实际返回属于 bob 的测试数据",
                },
            ],
            **updates,
        }
    )


async def test_candidate_revision_idempotency_and_isolation(database, unique_name):
    _, box = await setup_case(database, unique_name)
    ref, _ = await execution_evidence(database, box)

    async def write(draft, **kwargs):
        async with database.transaction() as db:
            return await record_candidate(
                db, box.settings, session_id=box.session_id, mission_id=None, draft=draft, **kwargs
            )

    first = await write(draft_for(ref))
    repeated = await write(draft_for(ref))
    assert first["finding_id"] == repeated["finding_id"]
    assert repeated["revision"] == 1 and not repeated["content_changed"]
    fid = UUID(first["finding_id"])
    changed = await write(FindingDraft(steps=["补充真实前提"]), finding_id=fid, expected_revision=1)
    assert changed["revision"] == 2
    with pytest.raises(ApiError, match="已更新"):
        await write(FindingDraft(description="过期覆盖"), finding_id=fid, expected_revision=1)
    distinct = await write(draft_for(ref, entry="/other-asset"))
    assert distinct["finding_id"] != str(fid)
    with pytest.raises(ValidationError):
        FindingDraft.model_validate({"title": "伪造", "status": "confirmed"})
    _, foreign = await setup_case(database, unique_name + "foreign")
    foreign_ref, _ = await execution_evidence(database, foreign)
    with pytest.raises(ApiError, match="Session"):
        await write(draft_for(foreign_ref))
    early = await write(FindingDraft(title="只有异常现象", observed_behavior="尚不知影响"))
    assert early["status"] == "candidate" and early["evidence_refs"] == []
    same_title = await write(FindingDraft(title="只有异常现象", observed_behavior="尚不知影响"))
    assert same_title["finding_id"] != early["finding_id"], "未知资产的条目不能只凭相同标题合并"


async def test_real_review_report_and_weak_candidate_remains_candidate(database, unique_name):
    _, box = await setup_case(database, unique_name)
    ref, _ = await execution_evidence(database, box)
    async with database.transaction() as db:
        supported = await record_candidate(
            db, box.settings, session_id=box.session_id, mission_id=None, draft=draft_for(ref)
        )
        weak = await record_candidate(
            db,
            box.settings,
            session_id=box.session_id,
            mission_id=None,
            draft=FindingDraft(title="潜在批量订单导出", potential_impact="仅推测批量泄露"),
        )
    async with database.transaction() as db:
        verified = await review_finding(
            db,
            box.settings,
            session_id=box.session_id,
            finding_id=UUID(supported["finding_id"]),
            review=review_for(ref),
        )
        unverified = await review_finding(
            db,
            box.settings,
            session_id=box.session_id,
            finding_id=UUID(weak["finding_id"]),
            review=review_for(ref, assertions=[]),
        )
    assert verified["status"] == "confirmed"
    assert unverified["status"] == "candidate" and unverified["gaps"]
    result = await create_report_snapshot(database, box.artifacts, box.session_id)
    assert (result.confirmed_count, result.candidate_count) == (1, 1)
    async with database.session() as db:
        md = await db.get(ArtifactRow, result.markdown_artifact_id)
        snapshot = await db.scalar(
            select(ReportVersionRow).where(ReportVersionRow.session_id == box.session_id)
        )
        assert md and snapshot
        body = box.artifacts.read_bytes(md.relative_key).decode()
        assert "app.example.test/api/orders/bob-1" in body
        assert "原始请求：未保存" in body and "尚未验证的潜在影响" in body
        assert "已有原件证据复查，未执行新的独立测试" in body
        assert "proof" in body and "BOB-SYNTHETIC" in body and "SHA256" in body
        assert "已检查 0" not in body and "## 弱点与后续链条" not in body
        assert snapshot.captured_snapshot["body"]["candidates"][0]["title"] == "潜在批量订单导出"
        review_row = await db.get(VerificationRow, UUID(verified["verification_id"]))
        assert review_row and review_row.performed_by == "code"
        assert review_row.tested_conditions["sources"][0]["executor_id"] == "local-fixture"


@pytest.mark.parametrize(
    "kind",
    ["unknown", "write_file", "truncated", "tampered", "wrong_assertion", "duplicate_labels"],
)
async def test_review_rejects_forged_or_insufficient_proof(database, unique_name, kind):
    _, box = await setup_case(database, unique_name)
    ref, _ = await execution_evidence(
        database,
        box,
        status="unknown" if kind == "unknown" else "succeeded",
        tool="write_file" if kind == "write_file" else "run_script",
        truncated=kind == "truncated",
    )
    async with database.transaction() as db:
        result = await record_candidate(
            db, box.settings, session_id=box.session_id, mission_id=None, draft=draft_for(ref)
        )
    review = review_for(ref)
    if kind == "wrong_assertion":
        review.assertions[1].expected = "UNOBSERVED"
    if kind == "duplicate_labels":
        review.assertions[1].pointer, review.assertions[1].expected = "/expected", "denied"
    if kind == "tampered":
        async with database.transaction() as db:
            artifact = await db.get(ArtifactRow, ref)
            assert artifact
            artifact.sha256 = "0" * 64
    if kind in {"wrong_assertion", "duplicate_labels"}:
        async with database.transaction() as db:
            receipt = await review_finding(
                db,
                box.settings,
                session_id=box.session_id,
                finding_id=UUID(result["finding_id"]),
                review=review,
            )
        assert receipt["status"] == "candidate" and receipt["gaps"]
    else:
        with pytest.raises(ApiError):
            async with database.transaction() as db:
                await review_finding(
                    db,
                    box.settings,
                    session_id=box.session_id,
                    finding_id=UUID(result["finding_id"]),
                    review=review,
                )


async def test_default_official_agent_tools_and_replay(database, unique_name):
    context, box = await setup_case(database, unique_name)
    names = {tool.name for tool in build_tools(default_selection(box.settings))}
    assert {tool.name for tool in FINDING_TOOLS} <= names

    def call(name, args, ident):
        return AIMessage(content="", tool_calls=[{"id": ident, "name": name, "args": args}])

    model = SteppedModel(
        steps=[
            lambda _: call(
                "record_finding",
                {"finding": {"title": "早期异常", "observed_behavior": "尚未复核"}},
                "create",
            ),
            lambda _: call("query_findings", {}, "list"),
            lambda _: call("generate_report", {}, "report"),
            lambda _: AIMessage(content="已保存候选及报告，未宣称漏洞成立。"),
        ]
    )
    agent = create_agent(
        model, tools=[record_finding, query_findings, generate_report], context_schema=type(context)
    )
    output = await agent.ainvoke(
        {"messages": [HumanMessage(content="保存有价值的早期线索并生成报告")]}, context=context
    )
    values = [
        json.loads(str(message.content))
        for message in output["messages"]
        if isinstance(message, ToolMessage)
    ]
    assert values[0].get("status") == "candidate" and values[2].get("version") == 1, values
    assert "markdown" in values[2]["exports"]
    # Same ToolCall replay is a read of the original domain receipt, including after later revisions.
    replay = await write_result(
        box,
        "create",
        "record_finding",
        {
            "finding": {"title": "早期异常", "observed_behavior": "尚未复核"},
            "finding_id": None,
            "expected_revision": None,
            "source_event_ids": None,
            "logical_key": None,
        },
    )
    assert replay == values[0]
    runtime = SimpleNamespace(context=context)
    assert isinstance(generate_report, StructuredTool) and generate_report.coroutine
    second = json.loads(await generate_report.coroutine(runtime=runtime, tool_call_id="report"))
    assert second["version"] == 1
    async with database.session() as db:
        assert (
            await db.scalar(
                select(func.count())
                .select_from(FindingRow)
                .where(FindingRow.session_id == box.session_id)
            )
            == 1
        )
        assert (
            await db.scalar(
                select(func.count())
                .select_from(ReportVersionRow)
                .where(ReportVersionRow.session_id == box.session_id)
            )
            == 1
        )
        page = await query_results(
            db, box.settings, session_id=box.session_id, mission_id=None, action="list"
        )
        assert len(page["findings"]) == 1


async def test_worker_receipt_conversion_is_immutable_and_idempotent(database, evidence_case):  # noqa: F811
    from agent_workbench.contracts.collaboration import WorkerFindingRequest
    from agent_workbench.domain.collaboration import CollaborationService, collaboration_signature
    from agent_workbench.persistence.tables import AgentDelegationRow, DelegationCollaborationRow
    from tests.integration.test_ultra_delegations import TOKEN
    from tests.integration.test_worker_evidence import artifact

    manager, _, read, delegation_id, cfg = evidence_case
    artifact_id = await artifact(
        database, cfg, manager.session_id, b"local source: unexpected authorization result"
    )
    receipt = await read(artifact_id=artifact_id)
    async with database.transaction() as db:
        host = await db.get(AgentDelegationRow, delegation_id)
        assert host
        host.handoff_snapshot = {
            **host.handoff_snapshot,
            "collaboration_access": "collaboration_v1",
        }
        host.authorization_snapshot = {
            **host.authorization_snapshot,
            "tool_allowlist": ["report_finding", "publish_observation"],
        }
        identity = {
            "task_id": host.a2a_task_id,
            "worker_id": host.worker_id,
            "context_id": host.context_id,
        }
    service = CollaborationService(database, cfg)
    value = WorkerFindingRequest(
        **identity,
        tool_call_id="finding-source",
        summary="带真实收据的候选",
        background="完整候选说明",
        evidence_reads=[receipt["read_ref"]],
    )
    event = await service.report(
        delegation_id, value, collaboration_signature(TOKEN, delegation_id, value)
    )
    observation = value.model_copy(
        update={
            "tool_call_id": "ordinary-refutation",
            "observation_kind": "refutation",
            "notify_main": False,
        }
    )
    observation_event = await service.report(
        delegation_id, observation, collaboration_signature(TOKEN, delegation_id, observation)
    )
    async with database.session() as db:
        original = await db.get(DelegationCollaborationRow, UUID(event["event_id"]))
        assert original
        payload_before = json.dumps(original.payload, sort_keys=True)
        source = await worker_source(db, cfg, manager.session_id, original.id)
        assert source["background"] == "完整候选说明" and source["evidence_refs"] == [
            str(artifact_id)
        ]
        page = await query_results(
            db,
            cfg,
            session_id=manager.session_id,
            mission_id=None,
            action="worker_candidates",
            limit=1,
        )
        assert [item["event_id"] for item in page["worker_candidates"]] == [event["event_id"]]

    async def convert():
        async with database.transaction() as db:
            return await record_candidate(
                db,
                cfg,
                session_id=manager.session_id,
                mission_id=None,
                draft=FindingDraft(title="Main 整理的候选"),
                source_event_ids=[UUID(event["event_id"])],
            )

    first, second = await convert(), await convert()
    assert first["finding_id"] == second["finding_id"] and second["revision"] == 1
    async with database.session() as db:
        saved = await db.get(FindingRow, UUID(first["finding_id"]))
        raw = await db.get(DelegationCollaborationRow, UUID(event["event_id"]))
        assert saved and raw and json.dumps(raw.payload, sort_keys=True) == payload_before
        stored_source = saved.applicability["src"]["sources"][0]
        assert stored_source["delegation_id"] == str(delegation_id)
        assert stored_source["context_id"] == str(identity["context_id"])
        assert stored_source["evidence_reads"][0]["receipt_id"] == receipt["read_ref"]["receipt_id"]
        page = await query_results(
            db, cfg, session_id=manager.session_id, mission_id=None, action="worker_candidates"
        )
        assert page["worker_candidates"] == []
    with pytest.raises(ApiError, match="普通观察"):
        async with database.session() as db:
            await worker_source(db, cfg, manager.session_id, UUID(observation_event["event_id"]))
    another = value.model_copy(update={"tool_call_id": "separate-worker-candidate"})
    another_event = await service.report(
        delegation_id, another, collaboration_signature(TOKEN, delegation_id, another)
    )
    async with database.transaction() as db:
        distinct = await record_candidate(
            db,
            cfg,
            session_id=manager.session_id,
            mission_id=None,
            draft=FindingDraft(title="Main 整理的候选"),
            source_event_ids=[UUID(another_event["event_id"])],
        )
        assert distinct["finding_id"] != first["finding_id"], "不同上报不能因标题相同被自动合并"
    async with database.transaction() as db:
        original = await db.get(DelegationCollaborationRow, UUID(event["event_id"]))
        assert original
        original.payload = {
            **original.payload,
            "evidence_reads": [{**receipt["read_ref"], "receipt_id": str(uuid4())}],
        }
    with pytest.raises(ApiError, match="收据"):
        await convert()


async def test_inline_candidate_keeps_work_item_and_attempt(database, settings, monkeypatch):
    from agent_workbench.contracts.collaboration import WorkerFindingRequest
    from agent_workbench.domain.collaboration import CollaborationService, collaboration_signature
    from agent_workbench.persistence.tables import AgentDelegationRow
    from tests.integration.test_work_items import TOKEN, _create_t2, make_mission, patch_transport

    cfg = settings.model_copy(update={"ultra_worker_token": TOKEN})
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    created = await _create_t2(database, cfg, fixture, call_id="src-inline", start_inline=True)
    work_id = UUID(created["work_item"]["id"])
    async with database.transaction() as db:
        host = await db.get(AgentDelegationRow, fixture.worker_id)
        assert host
        host.authorization_snapshot = {
            **host.authorization_snapshot,
            "tool_allowlist": [*host.authorization_snapshot["tool_allowlist"], "report_finding"],
        }
        value = WorkerFindingRequest(
            task_id=host.a2a_task_id,
            worker_id=host.worker_id,
            context_id=host.context_id,
            tool_call_id="inline-candidate",
            work_item_id=work_id,
            summary="内联工作候选；证据尚缺",
        )
    event = await CollaborationService(database, cfg).report(
        fixture.worker_id, value, collaboration_signature(TOKEN, fixture.worker_id, value)
    )
    async with database.transaction() as db:
        result = await record_candidate(
            db,
            cfg,
            session_id=fixture.session_id,
            mission_id=fixture.mission_id,
            draft=FindingDraft(title="内联业务异常"),
            source_event_ids=[UUID(event["event_id"])],
        )
        row = await db.get(FindingRow, UUID(result["finding_id"]))
        assert row
        source = row.applicability["src"]["sources"][0]
        assert source["work_item_id"] == str(work_id)
        assert source["attempt_id"] == created["attempt_id"]
        assert source["execution_delegation_id"] == created["attempt_id"]
        assert source["delegation_id"] == str(fixture.worker_id)
        from agent_workbench.persistence.tables import MissionRow

        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission
        mission.status = "completed"  # 本例无远端执行；避免自己的事件被后续全局调度测试认领。


async def test_review_checks_real_worker_identity(database, unique_name):
    from agent_workbench.persistence.tables import AgentDelegationRow

    _, box = await setup_case(database, unique_name)
    ref, operation_id = await execution_evidence(database, box)
    async with database.transaction() as db:
        result = await record_candidate(
            db, box.settings, session_id=box.session_id, mission_id=None, draft=draft_for(ref)
        )
        delegation_id, context_id = uuid4(), uuid4()
        db.add(
            AgentDelegationRow(
                id=delegation_id,
                parent_session_id=box.session_id,
                parent_run_id=box.run_id,
                parent_tool_call_id="identity-proof",
                request_digest="b" * 64,
                context_id=context_id,
                worker_id="actual-worker",
                objective="local fixture",
                handoff_snapshot={},
                authorization_snapshot={},
                context_refs=[],
                state="completed",
                summary="",
                cancel_requested=False,
            )
        )
        operation = await db.get(ToolOperationRow, operation_id)
        assert operation
        operation.execution_context = {
            "agent_delegation_id": str(delegation_id),
            "context_id": str(context_id),
            "worker_id": "forged-worker",
        }
    with pytest.raises(ApiError, match="执行身份"):
        async with database.transaction() as db:
            await review_finding(
                db,
                box.settings,
                session_id=box.session_id,
                finding_id=UUID(result["finding_id"]),
                review=review_for(ref),
            )


async def test_verified_revision_change_cannot_reuse_confirmation_in_new_report(
    database, unique_name
):
    from agent_workbench.domain.findings import FindingService

    _, box = await setup_case(database, unique_name)
    ref, _ = await execution_evidence(database, box)
    async with database.transaction() as db:
        result = await record_candidate(
            db, box.settings, session_id=box.session_id, mission_id=None, draft=draft_for(ref)
        )
        fid = UUID(result["finding_id"])
        await review_finding(
            db, box.settings, session_id=box.session_id, finding_id=fid, review=review_for(ref)
        )
    report = await create_report_snapshot(database, box.artifacts, box.session_id)
    async with database.session() as db:
        original = await db.get(ArtifactRow, report.markdown_artifact_id)
        assert original
        original_hash = original.sha256
        original_key = original.relative_key
    extra, _ = await execution_evidence(
        database, box, b"new evidence outside the reviewed revision"
    )
    async with database.transaction() as db:
        await FindingService(db).upsert_weakness(
            session_id=box.session_id, weakness_id=fid, evidence_refs=[str(extra)]
        )
    with pytest.raises(ApiError, match="修订"):
        await create_report_snapshot(database, box.artifacts, box.session_id)
    assert box.artifacts.verify(original_key, original_hash), "旧不可变报告仍可校验"
