"""P2 纯减法剪枝回归验收：默认关闭 update_plan、旧 Run 恢复兼容、图同步条件与单 SQL 门卫。"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock

import pytest
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import event

from agent_workbench.agent.context import RunContext
from agent_workbench.agent.middleware.command_guard import CommandGuardMiddleware
from agent_workbench.agent.middleware.context_builder import ContextBuilderMiddleware
from agent_workbench.agent.middleware.working_context import WorkingContextMiddleware
from agent_workbench.agent.signals import GraphRunAborted, LeaseLostError
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.config.settings import Settings, settings_for_run
from agent_workbench.contracts.enums import RunStatus
from agent_workbench.contracts.identity import ScopeSnapshot
from agent_workbench.domain.run_state import create_run
from agent_workbench.domain.scope import ScopePolicy
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.persistence.repositories import SessionRepository
from agent_workbench.persistence.tables import RunRow, SessionRow
from agent_workbench.tools.registry import ToolSelection, build_tools, default_selection
from agent_workbench.tools.session_graph import get_graph
from tests.support.scripted_model import ScriptedChatModel, final_text, tool_call

pytestmark = pytest.mark.integration


def test_default_selection_omits_update_plan_and_retains_explicit_opt_in() -> None:
    cfg = cast(Any, Settings)(_env_file=None)
    assert cfg.task_planning_enabled is False
    assert cfg.graph_per_round_sync is False

    default_chosen = default_selection(cfg)
    assert default_chosen.task is False
    assert default_chosen.graph is True
    default_names = {tool.name for tool in build_tools(default_chosen)}
    assert "update_plan" not in default_names
    assert "get_graph" in default_names

    # Explicit ToolSelection keeps backward compatibility for tests/opt-in callers.
    explicit_names = {tool.name for tool in build_tools(ToolSelection(ultra=True))}
    assert "update_plan" in explicit_names and "get_graph" in explicit_names


async def test_legacy_run_snapshot_resumes_pending_update_plan_checkpoint(database, settings) -> None:
    async with database.transaction() as db:
        session = await SessionRepository(db).create(
            project_id=None,
            title="p2-legacy-plan",
            scope_snapshot={},
            policy_snapshot={},
            execution_mode="ultra",
        )
        new_run = await create_run(
            db,
            session_id=session.id,
            objective="new-run",
            provider_id="fixture",
            model_name="fixture",
            config_snapshot={},
        )
        # New runs freeze both pruning toggles to False in config_snapshot.
        assert new_run.config_snapshot["task_planning_enabled"] is False
        assert new_run.config_snapshot["graph_per_round_sync"] is False

    new_cfg = settings_for_run(cast(Any, Settings)(_env_file=None), new_run.config_snapshot)
    assert new_cfg.task_planning_enabled is False
    assert new_cfg.graph_per_round_sync is False

    # Legacy runs (created before these toggles existed) fall back to True so pending update_plan calls survive restart.
    legacy_snapshot = {"decision_memory_mode": "current", "history_assistance_mode": "off"}
    legacy_cfg = settings_for_run(cast(Any, Settings)(_env_file=None), legacy_snapshot)
    assert legacy_cfg.task_planning_enabled is True
    assert legacy_cfg.graph_per_round_sync is True

    # Simulate an interrupted checkpoint with a pending update_plan call, resumed under legacy_cfg.
    saver = InMemorySaver()
    legacy_tools = build_tools(default_selection(legacy_cfg))
    legacy_box = SimpleNamespace(
        db=database,
        session_id=session.id,
        run_id=new_run.id,
        settings=legacy_cfg,
        artifacts=ArtifactStore(settings),
        assert_control_current=AsyncMock(),
    )
    config: RunnableConfig = {"configurable": {"thread_id": f"legacy-{session.id}"}}

    first_model = ScriptedChatModel(
        responses=[
            tool_call(
                "update_plan",
                {
                    "expected_plan_revision": 0,
                    "focus": "继续旧阶段待执行计划",
                },
                "legacy-plan-call",
            ),
            final_text("旧计划完成"),
        ]
    )
    first_graph = create_agent(
        first_model,
        tools=legacy_tools,
        state_schema=AgentGraphState,
        context_schema=RunContext,
        checkpointer=saver,
        interrupt_before=["tools"],
    )
    interrupted = await first_graph.ainvoke(
        cast(Any, {"messages": [HumanMessage(content="恢复旧任务")]}),
        config,
        context=RunContext(toolbox=cast(Any, legacy_box)),
    )
    assert any(
        isinstance(m, AIMessage) and any(c["name"] == "update_plan" for c in m.tool_calls)
        for m in interrupted["messages"]
    )
    assert not any(isinstance(m, ToolMessage) for m in interrupted["messages"])

    # Restart runtime from settings_for_run(legacy_snapshot) -> default_selection(legacy_cfg):
    resumed_cfg = settings_for_run(cast(Any, Settings)(_env_file=None), legacy_snapshot)
    resumed_tools = build_tools(default_selection(resumed_cfg))
    resumed_graph = create_agent(
        first_model,
        tools=resumed_tools,
        state_schema=AgentGraphState,
        context_schema=RunContext,
        checkpointer=saver,
    )
    resumed = await resumed_graph.ainvoke(
        None, config, context=RunContext(toolbox=cast(Any, legacy_box))
    )
    assert resumed["messages"][-1].content == "旧计划完成"
    assert any(
        isinstance(m, ToolMessage) and m.name == "update_plan" for m in resumed["messages"]
    )


async def test_working_context_skips_graph_and_dummy_sql_and_blackboard_v1_stays_isolated(
    database, settings, monkeypatch
) -> None:
    async with database.transaction() as db:
        session = await SessionRepository(db).create(
            project_id=None,
            title="p2-working-ctx",
            scope_snapshot={},
            policy_snapshot={},
            execution_mode="ultra",
        )
        run = await create_run(
            db,
            session_id=session.id,
            objective="test-ctx",
            provider_id="fixture",
            model_name="fixture",
            config_snapshot={},
        )
        db_run = await db.get(RunRow, run.id)
        assert db_run is not None
        db_run.status = "running"
        db_run.owner = "owner-1"
        db_run.lease_until = datetime.now(UTC) + timedelta(minutes=5)

    async def forbidden(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("graph_context should not be called here")

    monkeypatch.setattr("agent_workbench.agent.middleware.working_context.graph_context", forbidden)

    sql_statements: list[str] = []

    def _capture_sql(_conn: Any, _cursor: Any, statement: str, *_args: Any) -> None:
        sql_statements.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", _capture_sql)
    try:
        # 1) Default settings (graph_per_round_sync=False): no graph_context, no leads/findings SQL.
        default_box = SimpleNamespace(
            db=database,
            session_id=session.id,
            run_id=run.id,
            settings=settings.model_copy(
                update={"graph_per_round_sync": False, "graph_bounded_review": False, "graph_inject_every_round": False}
            ),
            scope=ScopePolicy(ScopeSnapshot(revision=1, mode="instruction", rules=[])),
            working_context=None,
        )
        mw = WorkingContextMiddleware()
        await mw.abefore_model(
            cast(Any, {"messages": [HumanMessage(content="probe")]}),
            cast(Any, SimpleNamespace(context=RunContext(toolbox=cast(Any, default_box)))),
        )
        assert not any("FROM leads" in s or "FROM findings" in s for s in sql_statements)
        assert "session_memory" not in (default_box.working_context or {})

        # 2) Even if graph_per_round_sync=True, blackboard_v1 must never enter graph_context().
        bb_box = SimpleNamespace(
            db=database,
            session_id=session.id,
            run_id=run.id,
            settings=settings.model_copy(
                update={"graph_per_round_sync": True, "decision_memory_mode": "blackboard_v1"}
            ),
            working_context=None,
        )
        await mw.abefore_model(
            cast(Any, {"messages": [HumanMessage(content="probe")]}),
            cast(Any, SimpleNamespace(context=RunContext(toolbox=cast(Any, bb_box)))),
        )
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", _capture_sql)

    # 3) Explicit ContextBuilder omits "已提交计划版本" and "### 边界提醒" for fresh runs.
    captured_msgs: list[Any] = []

    async def fake_handler(req: Any) -> Any:
        captured_msgs.extend(req.messages)
        return SimpleNamespace(result=[AIMessage(content="ok")])

    cb = ContextBuilderMiddleware()
    ctx = RunContext(toolbox=cast(Any, default_box))
    req = SimpleNamespace(
        messages=[HumanMessage(content="probe")],
        state={"objective": "probe"},
        system_message=None,
        tools=[],
        model=None,
        model_settings=None,
        tool_choice=None,
        runtime=SimpleNamespace(context=ctx),
        override=lambda **kw: SimpleNamespace(messages=kw["messages"], runtime=req.runtime),
    )
    await cb.awrap_model_call(cast(Any, req), fake_handler)
    projected = str(captured_msgs[-1].content)
    assert "已提交计划版本" not in projected
    assert "### 边界提醒" not in projected

    # 4) Explicit get_graph(include_pending=True) still fetches pending page on demand.
    graph_box = SimpleNamespace(
        db=database,
        session_id=session.id,
        run_id=run.id,
        owner="owner-1",
        owner_generation=0,
        control_version=0,
        settings=settings.model_copy(update={"graph_per_round_sync": False}),
        graph_sync_snapshot=None,
    )
    raw_graph = await cast(Any, get_graph).coroutine(
        runtime=SimpleNamespace(context=SimpleNamespace(toolbox=graph_box)),
        include_pending=True,
    )
    parsed = json.loads(raw_graph)
    assert parsed["pending_page"]["page_id"] and "pending" in parsed["pending_page"]
    assert graph_box.graph_sync_snapshot is not None


async def test_command_guard_uses_single_select_and_enforces_ownership_status_and_scope(
    database, settings
) -> None:
    async with database.transaction() as db:
        session = await SessionRepository(db).create(
            project_id=None,
            title="p2-guard",
            scope_snapshot={"revision": 1, "mode": "instruction", "rules": []},
            policy_snapshot={},
            execution_mode="ultra",
        )
        run = await create_run(
            db,
            session_id=session.id,
            objective="guard",
            provider_id="fixture",
            model_name="fixture",
            config_snapshot={},
        )
        db_run = await db.get(RunRow, run.id)
        db_session = await db.get(SessionRow, session.id)
        assert db_run is not None and db_session is not None
        db_run.owner = "owner-1"
        db_run.owner_generation = 2
        db_run.lease_until = datetime.now(UTC) + timedelta(minutes=5)
        db_run.control_version = 7
        db_session.scope_snapshot = {"revision": 2, "mode": "scoped", "rules": []}

    box = SimpleNamespace(
        db=database,
        session_id=session.id,
        run_id=run.id,
        owner="owner-1",
        owner_generation=2,
        scope=ScopePolicy(ScopeSnapshot(revision=1, mode="instruction", rules=[])),
        scope_revision=1,
        control_version=0,
        settings=settings,
    )
    guard = CommandGuardMiddleware()
    guard._consume_one = AsyncMock(return_value=None)  # type: ignore[method-assign]
    guard._replay_delivery = AsyncMock(return_value=None)  # type: ignore[method-assign]

    sql_selects: list[str] = []

    def _count_select(_conn: Any, _cursor: Any, statement: str, *_args: Any) -> None:
        if statement.lstrip().upper().startswith("SELECT"):
            sql_selects.append(statement)

    event.listen(database.engine.sync_engine, "before_cursor_execute", _count_select)
    try:
        update = await guard.abefore_model(
            cast(Any, {"messages": []}),
            cast(Any, SimpleNamespace(context=RunContext(toolbox=cast(Any, box)))),
        )
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", _count_select)

    assert len(sql_selects) == 1
    assert update is not None and update["dispatch_control_version"] == 7
    assert box.control_version == 7
    assert box.scope_revision == 2 and box.scope.snapshot.mode == "scoped"

    # Lease / generation mismatch raises LeaseLostError.
    bad_owner_box = SimpleNamespace(**{**box.__dict__, "owner": "stale-owner"})
    with pytest.raises(LeaseLostError):
        await guard.abefore_model(
            cast(Any, {"messages": []}),
            cast(Any, SimpleNamespace(context=RunContext(toolbox=cast(Any, bad_owner_box)))),
        )

    # Paused / Cancelled states abort cleanly.
    async with database.transaction() as db:
        db_run = await db.get(RunRow, run.id)
        assert db_run is not None
        db_run.status = str(RunStatus.PAUSING)
    with pytest.raises(GraphRunAborted, match="paused"):
        await guard.abefore_model(
            cast(Any, {"messages": []}),
            cast(Any, SimpleNamespace(context=RunContext(toolbox=cast(Any, box)))),
        )
