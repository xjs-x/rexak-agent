"""Retired execution cannot resume, while normal runs and cancellation remain usable."""

import pytest

from agent_workbench.contracts.errors import ApiError
from agent_workbench.domain.run_state import assert_supported_run_config


def test_retired_run_rejected_without_rewriting_its_snapshot():
    snapshot = {"continuous_competition": {"competition_id": "historical"}, "execution_mode": "ultra"}
    with pytest.raises(ApiError, match="历史记录保留只读"):
        assert_supported_run_config(snapshot)
    assert snapshot["continuous_competition"] == {"competition_id": "historical"}
    assert_supported_run_config({"execution_mode": "ultra"})
    assert_supported_run_config({"continuous_competition": None})


def test_generic_main_assembly_has_no_platform_configuration(tmp_path):
    from langchain.agents import create_agent
    from langgraph.checkpoint.memory import InMemorySaver
    from pydantic_settings import SettingsConfigDict

    from agent_workbench.agent.factory import build_agent_middleware
    from agent_workbench.agent.prompts.system import SYSTEM_PROMPT
    from agent_workbench.config.catalog import default_price_catalog
    from agent_workbench.config.settings import Settings
    from agent_workbench.models.provider import ModelBinding, resolve_provider_profile
    from agent_workbench.tools.registry import ToolSelection, build_tools
    from tests.support.scripted_model import ScriptedChatModel, final_text

    class IsolatedSettings(Settings):
        model_config = SettingsConfigDict(env_file=None)

    settings = IsolatedSettings(data_root=tmp_path)
    tools = build_tools(ToolSelection(ultra=True))
    assert not any(tool.name.startswith("ctfy_") for tool in tools)
    model = ScriptedChatModel(responses=[final_text("Synthetic completion")])
    binding = ModelBinding(profile=resolve_provider_profile(settings=settings))
    graph = create_agent(
        model, tools=tools, system_prompt=SYSTEM_PROMPT,
        middleware=build_agent_middleware(model, binding, settings, tools, default_price_catalog()),
        checkpointer=InMemorySaver(),
    )
    assert graph is not None

