"""Main 的少量成果入口；不向 Worker 开放领域数据库写入。"""

import json
from typing import Annotated, Any, Literal
from uuid import UUID

from langchain.tools import ToolRuntime
from langchain_core.tools import InjectedToolCallId, tool
from pydantic import Field

from agent_workbench.agent.context import RunContext
from agent_workbench.contracts.enums import ErrorCode, ToolEffectClass
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.finding_pipeline import EvidenceReview, FindingDraft
from agent_workbench.domain.finding_pipeline import query_results, record_candidate, review_finding
from agent_workbench.domain.reports import create_report_snapshot
from agent_workbench.evidence.redaction import redact_api_value
from agent_workbench.persistence.tables import RunRow, SessionRow
from agent_workbench.tools.operation import OperationRegistry


def response(value: Any) -> str:
    if isinstance(value, dict) and "error" in value:
        value = {**value, "status": "failed"}
    return json.dumps(redact_api_value(value), ensure_ascii=False, separators=(",", ":"))


async def result_scope(db, box):
    session = await db.get(SessionRow, box.session_id)
    run = await db.get(RunRow, box.run_id)
    if (
        not session
        or session.owner_id != box.settings.owner_id
        or session.status == "deleted"
        or not run
        or run.session_id != session.id
    ):
        raise ApiError(ErrorCode.NOT_FOUND, "成果 Session/Run 不可用")
    return run


async def write_result(box, call_id: str, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Operation 回执与领域写入同事务提交；重放只读原回执。"""
    async with box.db.transaction() as db:
        # 与现有协作和报告保持 Session → exploration 锁序。
        from sqlalchemy import select

        await db.scalar(select(SessionRow).where(SessionRow.id == box.session_id).with_for_update())
        run = await result_scope(db, box)
        prepared = await OperationRegistry(db).prepare(
            run_id=box.run_id,
            session_id=box.session_id,
            tool_call_id=call_id,
            tool_name=name,
            arguments=arguments,
            effect_class=ToolEffectClass.IDEMPOTENT_WRITE,
            policy_revision=box.policy_revision,
            scope_revision=box.scope_revision,
        )
        if prepared.replayed and prepared.row.result_snapshot:
            return prepared.row.result_snapshot
        if name == "record_finding":
            value = await record_candidate(
                db,
                box.settings,
                session_id=box.session_id,
                mission_id=run.mission_id,
                draft=FindingDraft.model_validate(arguments["finding"]),
                finding_id=UUID(arguments["finding_id"]) if arguments.get("finding_id") else None,
                expected_revision=arguments.get("expected_revision"),
                source_event_ids=[UUID(item) for item in arguments.get("source_event_ids") or []],
                logical_key=arguments.get("logical_key"),
            )
        else:
            value = await review_finding(
                db,
                box.settings,
                session_id=box.session_id,
                finding_id=UUID(arguments["finding_id"]),
                review=EvidenceReview.model_validate(arguments["review"]),
            )
        prepared.row.status = "succeeded"
        prepared.row.result_snapshot = value
        await db.flush()
        return value


@tool
async def record_finding(
    runtime: ToolRuntime[RunContext],
    tool_call_id: Annotated[str, InjectedToolCallId],
    finding: FindingDraft,
    finding_id: str | None = None,
    expected_revision: int | None = None,
    source_event_ids: Annotated[list[str] | None, Field(max_length=20)] = None,
    logical_key: Annotated[str | None, Field(max_length=256)] = None,
) -> str:
    """登记/修订正式 Finding，始终为 candidate。允许早期不完整线索，不补造未知字段。

    finding 内包含标题、类型、资产/入口、预期与观察、影响、前提/步骤、证据角色及修复建议。
    evidence 使用真实 Artifact ID，角色为 baseline/mutation/control/proof/supporting/refutation；
    角色和 impact_scope 是解释，不能确认漏洞。证明影响采用最小必要证据，不批量扩大测试。
    source_event_ids 关联 query_findings 找到的 Worker report_finding；服务端校验历史收据及输出，
    自动保留 Worker/Work Item/Attempt 来源，无需重新测试。普通观察不能冒充正式候选。
    修改时传 finding_id 和已读的 expected_revision，省略字段保留原值，证据累加。
    logical_key 可标识同一逻辑发现，仍按资产、身份、入口和前置条件隔离；不按标题相似度合并。
    """
    try:
        value = await write_result(
            runtime.context.toolbox,
            tool_call_id,
            "record_finding",
            {
                "finding": finding.model_dump(mode="json", exclude_unset=True),
                "finding_id": finding_id,
                "expected_revision": expected_revision,
                "source_event_ids": source_event_ids,
                "logical_key": logical_key,
            },
        )
        return response(value)
    except (ApiError, ValueError) as exc:
        return response({"error": exc.message if isinstance(exc, ApiError) else str(exc)})


@tool
async def query_findings(
    runtime: ToolRuntime[RunContext],
    action: Literal["list", "get", "worker_candidates", "worker_candidate"] = "list",
    identifier: str | None = None,
    query: str = "",
    status: str | None = None,
    mission_only: bool = False,
    unconverted_only: bool = True,
    offset: Annotated[int, Field(ge=0)] = 0,
    limit: Annotated[int, Field(ge=1, le=50)] = 20,
) -> str:
    """查询正式 Finding 与待转化 Worker 候选。list 支持关键词/状态及 Session 或当前 Mission。

    get + identifier 读取 Finding 完整结构、修订、证据来源及 Verification；
    worker_candidates 分页发现尚未转化的 report_finding，普通观察/反证保持独立语义；
    worker_candidate + 事件 ID 回读完整候选并校验原始收据/output_ref，可再 read_artifact 读正文。
    用 list 的资产/入口关键词及 get.related_finding_ids 查找相关发现，不自动判为同一漏洞。
    """
    box = runtime.context.toolbox
    try:
        async with box.db.session() as db:
            run = await result_scope(db, box)
            return response(
                await query_results(
                    db,
                    box.settings,
                    session_id=box.session_id,
                    mission_id=run.mission_id if mission_only else None,
                    action=action,
                    identifier=UUID(identifier) if identifier else None,
                    query=query,
                    status=status,
                    offset=offset,
                    limit=limit,
                    unconverted_only=unconverted_only,
                )
            )
    except (ApiError, ValueError) as exc:
        return response({"error": exc.message if isinstance(exc, ApiError) else str(exc)})


@tool
async def review_finding_evidence(
    runtime: ToolRuntime[RunContext],
    tool_call_id: Annotated[str, InjectedToolCallId],
    finding_id: str,
    review: EvidenceReview,
) -> str:
    """复查候选原件并写入真实 Verification；不发送新的请求，不接受 verified=true。

    review.assertions 指定已绑定的 Artifact/role、json_equals（RFC6901 pointer）或 text_contains、
    expected 和 rationale；代码从完整原件计算断言，验证成功 Operation/Job 和 Worker 执行身份。
    request_confirmation 默认 false。只有断言均满足、有 proof 与 baseline/control、记录资产/入口/
    预期/观察/supported_impact 时才可确认，确认范围仅限可核对的断言和所述影响。
    interpretation/test_conditions 为模型解释，不能伪装成真实执行条件；请保留必要限制。
    mode=evidence_review 复用已有证据；independent_retest 还须提供真实且不同的 recheck_operation_ids。
    未满足条件仍记录 inconclusive Verification 并保留 candidate，gaps 说明缺少什么。
    """
    try:
        return response(
            await write_result(
                runtime.context.toolbox,
                tool_call_id,
                "review_finding_evidence",
                {"finding_id": finding_id, "review": review.model_dump(mode="json")},
            )
        )
    except (ApiError, ValueError) as exc:
        return response({"error": exc.message if isinstance(exc, ApiError) else str(exc)})


@tool
async def generate_report(
    runtime: ToolRuntime[RunContext],
    tool_call_id: Annotated[str, InjectedToolCallId],
) -> str:
    """按需调用既有 ReportService，生成当前 Session 的不可变报告版本及 Markdown/HTML 导出引用。

    先按研究需要整理 Finding/证据；不要求结束前必生成报告。候选与已确认成果分区，
    原件哈希或 Verification 不匹配时拒绝发布。相同 ToolCall 重放复用同一版本。
    """
    box = runtime.context.toolbox
    try:
        async with box.db.session() as db:
            await result_scope(db, box)
        result = await create_report_snapshot(
            box.db,
            box.artifacts,
            box.session_id,
            stage_metadata={
                "stage_key": f"agent-report:{box.run_id}:{tool_call_id}",
                "source": "agent_report",
            },
        )
        return response(
            {
                "version": result.version,
                "status": "completed",
                "confirmed_count": result.confirmed_count,
                "candidate_count": result.candidate_count,
                "markdown_artifact_id": str(result.markdown_artifact_id),
                "html_artifact_id": str(result.html_artifact_id),
                "exports": {
                    fmt: f"/api/sessions/{box.session_id}/reports/{result.version}/export?format={fmt}"
                    for fmt in ("markdown", "html")
                },
            }
        )
    except ApiError as exc:
        return response({"error": exc.message, "status": "failed"})


FINDING_TOOLS = [record_finding, query_findings, review_finding_evidence, generate_report]
