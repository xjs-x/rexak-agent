"""Retired runs cannot reach the model loop; their pause/cancel path remains available."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agent_workbench.api.app import create_app
from agent_workbench.contracts.errors import ApiError
from agent_workbench.domain.run_state import assert_resumable
from agent_workbench.persistence.tables import RunRow
from agent_workbench.runtime.runner import AgentRunner
from tests.integration.test_ultra_delegations import make_manager

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("status", ["queued", "waiting_user", "pausing", "cancelling"])
async def test_retired_scheduling_and_control(database, settings, status):
    old = await make_manager(database, settings)
    ordinary = await make_manager(database, settings)
    async with database.transaction() as db:
        run = await db.get(RunRow, old.run_id)
        assert run is not None
        run.config_snapshot = {**run.config_snapshot, "continuous_competition": {"competition_id": "archived"}}
        run.status = status
        normal = await db.get(RunRow, ordinary.run_id)
        assert normal is not None
        normal.status = "queued"
    runner = AgentRunner(database=database, settings=settings)
    candidates = await runner._candidate_runs(only_run_id=old.run_id)
    assert bool(candidates) is (status in {"pausing", "cancelling"})
    assert [r.id for r in await runner._candidate_runs(only_run_id=ordinary.run_id)] == [ordinary.run_id]
    async with database.session() as db:
        with pytest.raises(ApiError, match="历史记录保留只读"):
            await assert_resumable(db, old.run_id)


@pytest.mark.parametrize("status", ["running", "recovering", "waiting_tool"])
async def test_retired_startup_and_job_wakeup_preserve_history(database, settings, status):
    from agent_workbench.domain.run_state import claim_run
    from agent_workbench.runtime.jobs import _wake_run
    from agent_workbench.runtime.recovery import decide_recovering_runs, recover_stale_runs

    old = await make_manager(database, settings)
    async with database.transaction() as db:
        run = await db.get(RunRow, old.run_id)
        assert run is not None
        snapshot = {**run.config_snapshot, "continuous_competition": {"competition_id": "archived"}}
        run.config_snapshot = snapshot
        run.status = status
        run.lease_until = datetime.now(UTC) - timedelta(minutes=5)
    assert await recover_stale_runs(database, only_run_id=old.run_id) == []
    result = await decide_recovering_runs(database, executor_reachable=True, only_run_id=old.run_id)
    assert result["requeued"] == []
    assert not await _wake_run(database, old.run_id, summary="synthetic terminal event")
    async with database.transaction() as db:
        with pytest.raises(ApiError, match="历史记录保留只读"):
            await claim_run(db, run_id=old.run_id, owner="new-runner", lease_seconds=30)
        run = await db.get(RunRow, old.run_id)
        assert run is not None
        assert run.status == status and run.config_snapshot == snapshot


@pytest.mark.parametrize("historical_status", ["paused", "completed", "failed", "cancelled"])
async def test_api_rejects_retired_parameters_and_resume(database, settings, historical_status):
    old = await make_manager(database, settings)
    async with database.transaction() as db:
        run = await db.get(RunRow, old.run_id)
        assert run is not None
        run.config_snapshot = {**run.config_snapshot, "continuous_competition": {"competition_id": "archived"}}
        run.status = historical_status
    with TestClient(create_app()) as api:
        headers = {"X-Workbench-CSRF": api.post("/api/session").json()["csrf_token"], "Idempotency-Key": str(uuid4())}
        response = api.post(f"/api/runs/{old.run_id}/resume", json={}, headers=headers)
        assert response.status_code == 409 and "退役" in response.text
        response = api.post(f"/api/sessions/{old.session_id}/messages", json={"content": "continue"}, headers=headers)
        assert response.status_code == 409 and "退役" in response.text
        response = api.post(f"/api/sessions/{old.session_id}/messages", json={"content": "new", "continuous_competition": None}, headers=headers)
        assert response.status_code == 422 and "退役" in response.text
        response = api.post("/api/sessions", json={"title": "new", "initial_objective": "fixture", "continuous_competition": {"competition_id": "archived"}}, headers=headers)
        assert response.status_code == 422
