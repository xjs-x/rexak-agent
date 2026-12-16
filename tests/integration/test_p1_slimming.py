"""P1 结构减负与能力增强回归测试。"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
from langchain.agents.middleware import ModelResponse
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool
from pydantic import SecretStr

from agent_workbench.agent.middleware.compaction import build_compaction_middleware
from agent_workbench.agent.middleware.model_observer import ModelObserverMiddleware
from agent_workbench.config.settings import Settings
from agent_workbench.contracts.enums import FindingCategory, ToolEffectClass
from agent_workbench.contracts.errors import ApiError
from agent_workbench.contracts.finding_pipeline import (
    EvidenceAssertion,
    EvidenceBinding,
    EvidenceReview,
    FindingDraft,
)
from agent_workbench.domain.finding_pipeline import record_candidate, review_finding
from agent_workbench.domain.run_timing import RunTiming
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.models.openai_compatible import ReasoningChatOpenAI
from agent_workbench.models.provider import ProviderProfile
from agent_workbench.persistence.repositories import (
    ArtifactRepository,
    SessionRepository,
    ToolJobRepository,
)
from agent_workbench.persistence.tables import RunRow, ToolOperationRow
from agent_workbench.runtime.runner import SEGMENT_RECURSION_LIMIT
from agent_workbench.tools.catalog import catalog_tool, is_deferred
from agent_workbench.tools.jobs import export_execution_output
from agent_workbench.tools.operation import OperationRegistry
from agent_workbench.tools.registry import ToolSelection, build_tools


def test_p1_segment_compaction_and_catalog_reduction_boundaries() -> None:
    cfg = cast(Any, Settings)(_env_file=None)
    assert cfg.segment_decision_rounds == 12
    assert cfg.context_trigger_ratio == 0.7
    assert SEGMENT_RECURSION_LIMIT == 400

    @tool
    def dummy_tool() -> str:
        """Dummy."""
        return "ok"

    profile = ProviderProfile(
        provider_id="fixture",
        model_name="fixture",
        base_url="http://localhost",
        secret_ref="k",
        context_limit=200_000,
        output_reserve=4096,
    )
    reasoning_model = ReasoningChatOpenAI(
        model="fixture",
        api_key=SecretStr("k"),
        base_url="http://localhost",
    )
    mw = build_compaction_middleware(
        reasoning_model,
        max_input_tokens=profile.input_budget_tokens,
        trigger_fraction=cfg.context_trigger_ratio,
        profile=profile,
        tools=[dummy_tool],
    )
    allowed = int(profile.input_budget_tokens * (1 - profile.budget_safety_margin_ratio))
    assert mw.keep == ("tokens", max(1, min(100_000, int(allowed * 0.35))))
    # 审查意见修正：reasoning_content 会被 ReasoningChatOpenAI 真实重发，预算统计必须继续计入。
    assert mw.token_counter is not None
    plain_tokens = mw.token_counter([AIMessage(content="ok")])
    with_reasoning_tokens = mw.token_counter(
        [AIMessage(content="ok", additional_kwargs={"reasoning_content": "step " * 400})]
    )
    assert with_reasoning_tokens > plain_tokens + 200

    # Catalog reduction: immediate tools decreased vs pre-P1 while retaining core HTTP/command/browser/PTY/delegation.
    tools = build_tools(ToolSelection(ultra=True))
    immediate = [t for t in tools if not is_deferred(t.name)]
    assert len(immediate) <= 40
    assert {
        "http_request",
        "run_command",
        "run_script",
        "browser_navigate",
        "shell_open",
        "delegate_task",
    } <= {t.name for t in immediate}
    assert is_deferred("get_graph") and is_deferred("generate_report")

    # search_tools defaults to auto-loading top 5 matching results.
    catalog = catalog_tool(tools)
    schema = convert_to_openai_tool(catalog)["function"]["parameters"]
    assert schema["properties"]["limit"]["default"] == 5
    assert schema["properties"]["load_results"]["default"] is True


async def test_model_observer_omits_host_run_time_when_no_budget(monkeypatch) -> None:
    async def fake_invoke_attempt(send, **kwargs):  # type: ignore[no-untyped-def]
        prepare = kwargs.get("prepare_attempt")
        if prepare is not None:
            prepare()
        return await send()

    monkeypatch.setattr(
        "agent_workbench.agent.middleware.model_observer.invoke_attempt", fake_invoke_attempt
    )
    middleware = ModelObserverMiddleware()
    captured: list[list[Any]] = []

    async def capture(req: Any) -> ModelResponse[Any]:
        captured.append(list(req.messages))
        return ModelResponse(result=[AIMessage(content="ok")])

    started = datetime(2026, 12, 16, 0, 0, tzinfo=UTC)
    toolbox = SimpleNamespace(run_id=uuid4(), context_manifest=None)
    no_budget_timing = RunTiming(started_at=started, budget_seconds=None)
    req_no_budget = SimpleNamespace(
        messages=[HumanMessage(content="probe")],
        state={},
        system_message=None,
        tools=[],
        model=None,
        model_settings=None,
        tool_choice=None,
        runtime=SimpleNamespace(
            context=SimpleNamespace(toolbox=toolbox, model_stream=None, run_timing=no_budget_timing)
        ),
        override=lambda **kw: SimpleNamespace(
            messages=kw["messages"],
            runtime=req_no_budget.runtime,
        ),
    )
    await middleware.awrap_model_call(cast(Any, req_no_budget), capture)
    assert len(captured[0]) == 1

    budget_timing = RunTiming(started_at=started, budget_seconds=600)
    req_with_budget = SimpleNamespace(
        messages=[HumanMessage(content="probe")],
        state={},
        system_message=None,
        tools=[],
        model=None,
        model_settings=None,
        tool_choice=None,
        runtime=SimpleNamespace(
            context=SimpleNamespace(toolbox=toolbox, model_stream=None, run_timing=budget_timing)
        ),
        override=lambda **kw: SimpleNamespace(
            messages=kw["messages"],
            runtime=req_with_budget.runtime,
        ),
    )
    await middleware.awrap_model_call(cast(Any, req_with_budget), capture)
    assert len(captured[1]) == 2
    assert captured[1][-1].additional_kwargs["host_projection"] == "host_run_time"


async def test_export_execution_output_links_source_operation_and_marks_partial_truncated(
    database, settings
) -> None:
    store = ArtifactStore(settings)
    async with database.transaction() as db:
        session = await SessionRepository(db).create(
            project_id=None, title="p1-export", scope_snapshot={}, policy_snapshot={}
        )
        run = RunRow(
            id=uuid4(),
            session_id=session.id,
            objective="test",
            status="running",
            provider_id="fixture",
            model_name="fixture",
            price_catalog_version="1",
            config_snapshot={},
        )
        db.add(run)
        await db.flush()
        op = await OperationRegistry(db).prepare(
            run_id=run.id,
            session_id=session.id,
            tool_call_id="cmd-1",
            tool_name="run_command",
            arguments={"command": "cat huge"},
            effect_class=ToolEffectClass.SIDE_EFFECTING,
            policy_revision=1,
            scope_revision=1,
        )
        job_id = uuid4()
        op.row.status = "succeeded"
        op.row.job_id = job_id
        await ToolJobRepository(db).upsert(
            job_id=job_id, operation_id=op.operation_id, executor_id="fixture", state="exited"
        )

    full_bytes = b'{"flag": "ok", "full": true}'
    partial_bytes = b'{"flag": "partial"}'
    executor = SimpleNamespace(
        execution_raw_output=AsyncMock(
            side_effect=[
                {
                    "resource_id": str(job_id),
                    "stream": "stdout",
                    "stored_offset": 0,
                    "next_offset": len(full_bytes),
                    "observed_size": len(full_bytes),
                    "sha256": hashlib.sha256(full_bytes).hexdigest(),
                    "data_base64": base64.b64encode(full_bytes).decode(),
                    "at_current_end": True,
                    "collection_metadata_known": True,
                    "missing_ranges": [],
                    "missing_ranges_truncated": False,
                },
                {
                    "resource_id": str(job_id),
                    "stream": "stdout",
                    "stored_offset": 0,
                    "next_offset": len(partial_bytes),
                    "observed_size": len(partial_bytes) + 100,
                    "sha256": hashlib.sha256(partial_bytes).hexdigest(),
                    "data_base64": base64.b64encode(partial_bytes).decode(),
                    "at_current_end": False,
                    "collection_metadata_known": True,
                    "missing_ranges": [],
                    "missing_ranges_truncated": False,
                },
            ]
        )
    )
    toolbox = SimpleNamespace(
        db=database,
        session_id=session.id,
        artifacts=store,
        executor=executor,
        assert_control_current=AsyncMock(),
    )
    runtime = SimpleNamespace(context=SimpleNamespace(toolbox=toolbox))

    full_res = json.loads(
        await cast(Any, export_execution_output).coroutine(runtime=runtime, job_id=str(job_id))
    )
    partial_res = json.loads(
        await cast(Any, export_execution_output).coroutine(
            runtime=runtime, job_id=str(job_id), limit=len(partial_bytes)
        )
    )
    full_id = full_res["data"]["artifact_id"]
    partial_id = partial_res["data"]["artifact_id"]
    assert full_res["data"]["truncated"] is False
    assert partial_res["data"]["truncated"] is True

    async with database.session() as db:
        reloaded = await db.get(ToolOperationRow, op.operation_id)
        assert reloaded is not None
        assert full_id in reloaded.result_artifact_ids
        assert partial_id in reloaded.result_artifact_ids
        partial_artifact = await ArtifactRepository(db).get(UUID(partial_id))
        assert partial_artifact is not None and partial_artifact.truncated is True


async def test_running_or_unknown_metadata_export_cannot_confirm_and_concurrent_exports_merge(
    database, settings
) -> None:
    from agent_workbench.persistence.repositories import (
        ArtifactRepository,
        SessionRepository,
        ToolJobRepository,
    )
    from agent_workbench.persistence.tables import RunRow, ToolOperationRow
    from agent_workbench.tools import evidence as evidence_tool
    from agent_workbench.tools.jobs import export_execution_output
    from agent_workbench.tools.operation import OperationRegistry

    store = ArtifactStore(settings)
    proof_bytes = b'{"admin": true}'
    ctrl_bytes = b'{"admin": false}'
    stored_ctrl = store.write_bytes(ctrl_bytes, media_type="text/plain; charset=utf-8")

    async with database.transaction() as db:
        session = await SessionRepository(db).create(
            project_id=None, title="p1-running-export", scope_snapshot={}, policy_snapshot={}
        )
        run = RunRow(
            id=uuid4(),
            session_id=session.id,
            objective="export-completeness",
            status="running",
            provider_id="fixture",
            model_name="fixture",
            price_catalog_version="1",
            config_snapshot={},
        )
        db.add(run)
        await db.flush()
        op = await OperationRegistry(db).prepare(
            run_id=run.id,
            session_id=session.id,
            tool_call_id="cmd-live",
            tool_name="run_command",
            arguments={"command": "probe"},
            effect_class=ToolEffectClass.SIDE_EFFECTING,
            policy_revision=1,
            scope_revision=1,
        )
        job_id = uuid4()
        op.row.status = "succeeded"
        op.row.job_id = job_id
        await ToolJobRepository(db).upsert(
            job_id=job_id, operation_id=op.operation_id, executor_id="fixture", state="running"
        )
        ctrl_op = await OperationRegistry(db).prepare(
            run_id=run.id,
            session_id=session.id,
            tool_call_id="ctrl-1",
            tool_name="http_request",
            arguments={"url": "https://example.test/ctrl"},
            effect_class=ToolEffectClass.SIDE_EFFECTING,
            policy_revision=1,
            scope_revision=1,
        )
        ctrl_job = uuid4()
        ctrl_op.row.status = "succeeded"
        ctrl_op.row.job_id = ctrl_job
        ctrl_id = uuid4()
        ctrl_op.row.result_artifact_ids = [str(ctrl_id)]
        await ToolJobRepository(db).upsert(
            job_id=ctrl_job, operation_id=ctrl_op.operation_id, executor_id="fixture", state="succeeded"
        )
        await ArtifactRepository(db).create(
            artifact_id=ctrl_id,
            sha256=stored_ctrl.sha256,
            byte_size=stored_ctrl.byte_size,
            media_type=stored_ctrl.media_type,
            relative_key=stored_ctrl.relative_key,
            session_id=session.id,
            source_operation_id=ctrl_op.operation_id,
            sensitivity="internal",
            availability="available",
            captured_at=stored_ctrl.captured_at,
        )

    def _snap(stream: str, *, known: bool) -> dict[str, Any]:
        return {
            "resource_id": str(job_id),
            "stream": stream,
            "stored_offset": 0,
            "next_offset": len(proof_bytes),
            "observed_size": len(proof_bytes),
            "sha256": hashlib.sha256(proof_bytes).hexdigest(),
            "data_base64": base64.b64encode(proof_bytes).decode(),
            "at_current_end": True,
            "collection_metadata_known": known,
            "missing_ranges": [],
            "missing_ranges_truncated": False,
        }

    executor = SimpleNamespace(
        execution_raw_output=AsyncMock(
            side_effect=[
                _snap("stdout", known=False),
                _snap("stdout", known=True),
                _snap("stderr", known=True),
            ]
        )
    )
    toolbox = SimpleNamespace(
        db=database,
        session_id=session.id,
        artifacts=store,
        executor=executor,
        settings=settings,
        assert_control_current=AsyncMock(),
    )
    runtime = SimpleNamespace(context=SimpleNamespace(toolbox=toolbox))

    # Running + unknown metadata export stays truncated=True even when at_current_end=True.
    early = json.loads(
        await cast(Any, export_execution_output).coroutine(runtime=runtime, job_id=str(job_id))
    )
    assert early["data"]["truncated"] is True
    assert early["data"]["completeness"] == "partial"
    early_id = early["data"]["artifact_id"]

    # Settle job as exited, confirm partial snapshot CANNOT support confirmed, then re-export cleanly.
    async with database.transaction() as db:
        await ToolJobRepository(db).upsert(
            job_id=job_id, operation_id=op.operation_id, executor_id="fixture", state="exited"
        )
        finding = await record_candidate(
            db,
            settings,
            session_id=session.id,
            mission_id=None,
            draft=FindingDraft(
                title="Early export blocked from confirmed",
                category=FindingCategory.ACCESS_CONTROL,
                affected_asset="https://example.test/admin",
                entry="probe",
                expected_behavior="anonymous control denied",
                observed_behavior="early export claims admin=true",
                supported_impact="unauthorized admin read",
                evidence=[
                    EvidenceBinding(artifact_id=UUID(early_id), role="proof"),
                    EvidenceBinding(artifact_id=ctrl_id, role="control"),
                ],
                severity="high",
            ),
        )
    async with database.transaction() as db:
        with pytest.raises(ApiError, match="完整"):
            await review_finding(
                db,
                settings,
                session_id=session.id,
                finding_id=UUID(finding["finding_id"]),
                review=EvidenceReview(
                    expected_revision=finding["revision"],
                    interpretation="partial export must not confirm",
                    test_conditions="verified probe",
                    limitations="single endpoint",
                    request_confirmation=True,
                    assertions=[
                        EvidenceAssertion(
                            artifact_id=UUID(early_id),
                            role="proof",
                            predicate="json_equals",
                            pointer="/admin",
                            expected=True,
                            rationale="early snapshot",
                        ),
                        EvidenceAssertion(
                            artifact_id=ctrl_id,
                            role="control",
                            predicate="json_equals",
                            pointer="/admin",
                            expected=False,
                            rationale="control snapshot",
                        ),
                    ],
                ),
            )

    # Concurrent exports (stdout + stderr) keep distinct completeness ID and merge result_artifact_ids atomically.
    out_res, err_res = await asyncio.gather(
        cast(Any, export_execution_output).coroutine(runtime=runtime, job_id=str(job_id), stream="stdout"),
        cast(Any, export_execution_output).coroutine(runtime=runtime, job_id=str(job_id), stream="stderr"),
    )
    complete_out = json.loads(out_res)
    complete_err = json.loads(err_res)
    complete_id = complete_out["data"]["artifact_id"]
    err_id = complete_err["data"]["artifact_id"]
    assert complete_out["data"]["truncated"] is False
    assert complete_out["data"]["completeness"] == "complete"
    assert complete_id != early_id

    async with database.session() as db:
        reloaded = await db.get(ToolOperationRow, op.operation_id)
        assert reloaded is not None
        assert {early_id, complete_id, err_id}.issubset(set(reloaded.result_artifact_ids or []))

    # Exported execution log artifact is readable via read_artifact despite media_type=application/octet-stream.
    read_coro = cast(Any, evidence_tool.read_artifact).coroutine
    assert read_coro is not None
    read_res = json.loads(await read_coro(runtime=runtime, artifact_id=complete_id))
    assert '"admin": true' in read_res["data"]["text"]
    assert read_res["data"]["view"] == "target_text"


async def test_review_finding_accepts_browser_tools_and_rejects_untracked_terminal(
    database, settings
) -> None:
    store = ArtifactStore(settings)
    proof_bytes = b'{"admin": true}'
    ctrl_bytes = b'{"admin": false}'
    stored_proof = store.write_bytes(proof_bytes, media_type="text/plain; charset=utf-8")
    stored_ctrl = store.write_bytes(ctrl_bytes, media_type="text/plain; charset=utf-8")

    async with database.transaction() as db:
        session = await SessionRepository(db).create(
            project_id=None, title="p1-review", scope_snapshot={}, policy_snapshot={}
        )
        run = RunRow(
            id=uuid4(),
            session_id=session.id,
            objective="review",
            status="running",
            provider_id="fixture",
            model_name="fixture",
            price_catalog_version="1",
            config_snapshot={},
        )
        db.add(run)
        await db.flush()

        async def _make_provenance(tool_name: str, stored: Any) -> UUID:
            op = await OperationRegistry(db).prepare(
                run_id=run.id,
                session_id=session.id,
                tool_call_id=f"tc-{uuid4()}",
                tool_name=tool_name,
                arguments={},
                effect_class=ToolEffectClass.SIDE_EFFECTING,
                policy_revision=1,
                scope_revision=1,
            )
            job_id = uuid4()
            art_id = uuid4()
            op.row.status = "succeeded"
            op.row.job_id = job_id
            op.row.result_artifact_ids = [str(art_id)]
            await ToolJobRepository(db).upsert(
                job_id=job_id, operation_id=op.operation_id, executor_id="fixture", state="succeeded"
            )
            await ArtifactRepository(db).create(
                artifact_id=art_id,
                sha256=stored.sha256,
                byte_size=stored.byte_size,
                media_type=stored.media_type,
                relative_key=stored.relative_key,
                session_id=session.id,
                source_operation_id=op.operation_id,
                sensitivity="internal",
                availability="available",
                captured_at=stored.captured_at,
            )
            return art_id

        proof_id = await _make_provenance("browser_snapshot", stored_proof)
        ctrl_id = await _make_provenance("http_request", stored_ctrl)
        term_id = await _make_provenance("shell_read", stored_proof)

        finding = await record_candidate(
            db,
            settings,
            session_id=session.id,
            mission_id=None,
            draft=FindingDraft(
                title="Browser proof confirmed",
                category=FindingCategory.ACCESS_CONTROL,
                affected_asset="https://example.test/admin",
                entry="GET /admin",
                expected_behavior="anonymous control cannot view admin",
                observed_behavior="browser snapshot reveals admin=true",
                supported_impact="unauthorized admin state read",
                evidence=[
                    EvidenceBinding(artifact_id=proof_id, role="proof"),
                    EvidenceBinding(artifact_id=ctrl_id, role="control"),
                ],
                severity="high",
            ),
        )
        term_finding = await record_candidate(
            db,
            settings,
            session_id=session.id,
            mission_id=None,
            draft=FindingDraft(
                title="Shell read rejected",
                category=FindingCategory.ACCESS_CONTROL,
                affected_asset="https://example.test/term",
                entry="shell_read",
                expected_behavior="requires tracked job provenance",
                observed_behavior="untracked terminal read",
                supported_impact="none without job ledger",
                evidence=[
                    EvidenceBinding(artifact_id=term_id, role="proof"),
                    EvidenceBinding(artifact_id=ctrl_id, role="control"),
                ],
                severity="high",
            ),
        )

    async with database.transaction() as db:
        reviewed = await review_finding(
            db,
            settings,
            session_id=session.id,
            finding_id=UUID(finding["finding_id"]),
            review=EvidenceReview(
                expected_revision=finding["revision"],
                interpretation="browser snapshot confirms admin access vs anonymous control",
                test_conditions="verified browser session",
                limitations="single test endpoint",
                request_confirmation=True,
                assertions=[
                    EvidenceAssertion(
                        artifact_id=proof_id,
                        role="proof",
                        predicate="json_equals",
                        pointer="/admin",
                        expected=True,
                        rationale="browser snapshot body shows admin=true",
                    ),
                    EvidenceAssertion(
                        artifact_id=ctrl_id,
                        role="control",
                        predicate="json_equals",
                        pointer="/admin",
                        expected=False,
                        rationale="control response shows admin=false",
                    ),
                ],
            ),
        )
        assert reviewed["status"] == "confirmed"

        with pytest.raises(ApiError, match="真实测试原件"):
            await review_finding(
                db,
                settings,
                session_id=session.id,
                finding_id=UUID(term_finding["finding_id"]),
                review=EvidenceReview(
                    expected_revision=term_finding["revision"],
                    interpretation="terminal output alone cannot confirm without job provenance",
                    test_conditions="synthetic terminal read",
                    limitations="untracked control action",
                    request_confirmation=True,
                    assertions=[
                        EvidenceAssertion(
                            artifact_id=term_id,
                            role="proof",
                            predicate="text_contains",
                            expected="admin",
                            rationale="contains admin",
                        ),
                        EvidenceAssertion(
                            artifact_id=ctrl_id,
                            role="control",
                            predicate="text_contains",
                            expected="false",
                            rationale="contains false",
                        ),
                    ],
                ),
            )
