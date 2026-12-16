"""生产可见合同与退出路径；历史适配字段不构成新任务义务。"""

from dataclasses import replace
from typing import Any, cast
from uuid import uuid4

from agent_workbench.agent.factory import build_agent_middleware
from agent_workbench.agent.state import new_graph_state
from agent_workbench.config.catalog import default_price_catalog
from agent_workbench.config.settings import Settings
from agent_workbench.models.provider import ModelBinding
from agent_workbench.tools.registry import build_tools, default_selection
from agent_workbench.tools.task import update_plan
from tests.support.scripted_model import ScriptedChatModel, final_text
from tests.unit.test_context_budget import profile


def test_model_schemas_have_no_assessment_or_completion_proof():
    plan = cast(Any, update_plan.tool_call_schema).model_json_schema()
    assert plan["required"] == ["expected_plan_revision"]
    assert set(plan["properties"]) == {"expected_plan_revision", "steps", "focus", "rationale"}
    assert set(plan["$defs"]["PlanStepPatch"]["properties"]) == {
        "step_id",
        "description",
        "status",
        "rationale",
        "lead_id",
    }


def test_new_state_and_default_graph_do_not_activate_legacy_protocols():
    state = new_graph_state(session_id=uuid4(), run_id=uuid4(), objective="本地测试")
    assert state.get("state_schema_version") == 8
    assert not (
        {"completion_proposal", "finish_gate_feedback", "work_assessment", "coverage_revision", "progress_feedback", "report_retry_key"}
        & state.keys()
    )
    selected = default_selection(Settings())
    tools = build_tools(selected)
    tool_names = {item.name for item in tools}
    assert {"record_lead", "record_observation", "propose_finding", "record_weakness"}.isdisjoint(
        tool_names
    )
    assert "update_plan" not in tool_names
    legacy_names = {
        item.name for item in build_tools(replace(selected, graph=False, legacy_memory=True, task=True))
    }
    assert "update_plan" in legacy_names
    assert {"record_lead", "record_observation", "propose_finding", "record_weakness"}.isdisjoint(
        legacy_names
    )
    assert selected.skills and not selected.verification
    assert not (
        {"propose_completion", "record_weakness", "verify_finding", "verify_public_git_head"}
        & {t.name for t in tools}
    )
    middleware = build_agent_middleware(
        ScriptedChatModel(responses=[final_text("完成")]),
        ModelBinding(profile=profile(), request_timeout_seconds=30),
        Settings(),
        tools,
        default_price_catalog(),
    )
    names = {type(item).__name__ for item in middleware}
    assert "SkillsMiddleware" in names
    assert not ({"FinishGateMiddleware", "ProgressMiddleware", "StageReportMiddleware"} & names)
