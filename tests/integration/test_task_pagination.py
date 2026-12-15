"""协作任务超过 100 条时的分页、活跃项与刷新幂等。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import pytest

from agent_workbench.api.app import create_app
from agent_workbench.persistence.tables import (
    DelegationCollaborationRow,
    MissionEventRow,
    MissionRow,
    RunRow,
    WorkItemRow,
)
from tests.integration.test_work_items import _delegation, make_mission

pytestmark = pytest.mark.integration


async def test_cancelled_mission_keeps_reported_findings(database, settings, monkeypatch):
    monkeypatch.setattr("agent_workbench.api.delegations.get_database", lambda: database)
    fixture = await make_mission(database)
    source, output, event_id = uuid4(), uuid4(), uuid4()
    now = datetime.now(UTC)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission
        mission.status = "cancelled"
        db.add(DelegationCollaborationRow(
            id=event_id, delegation_id=fixture.worker_id, parent_run_id=fixture.first_run_id,
            sequence=1, direction="finding", request_digest="f" * 64, delivery_status="available",
            payload={"summary": "已找到两份清单", "evidence_reads": [{"artifact_id": str(source)}],
                     "output_refs": [{"artifact_id": str(source)}, {"artifact_id": str(output)}]},
        ))
        db.add(MissionEventRow(
            id=event_id, mission_id=mission.id, session_id=fixture.session_id, kind="worker_finding",
            source_delegation_id=fixture.worker_id, available_at=now, delivered_at=now,
        ))

    transport = httpx.ASGITransport(app=create_app(), client=("127.0.0.1", 50000))
    async with httpx.AsyncClient(transport=transport, base_url="http://test",
                                 headers={"X-Workbench-Token": settings.access_token}) as client:
        url = f"/api/sessions/{fixture.session_id}/worker-findings"
        response = await client.get(url, params={"mission_id": str(fixture.mission_id)})
        response.raise_for_status()
        finding, = response.json()
        assert finding["summary"] == "已找到两份清单"
        assert finding["evidence_refs"] == [str(source), str(output)]
        assert finding["delivered_at"] and finding["objective"] == "T1 Worker"
        assert (await client.get(url)).json() == []
        assert (await client.get(url, params={"mission_id": str(uuid4())})).json() == []


async def test_delegation_list_page_over_100(database, settings, monkeypatch):
    monkeypatch.setattr("agent_workbench.persistence.db.get_database", lambda: database)
    monkeypatch.setattr("agent_workbench.api.delegations.get_database", lambda: database)
    fixture = await make_mission(database)
    base = datetime.now(UTC) - timedelta(hours=2)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        run = await db.get(RunRow, fixture.first_run_id)
        assert mission and run
        for index in range(105):
            row = _delegation(mission, run, fixture.session_id, f"历史委派 {index}")
            row.id = uuid4()
            row.worker_id = str(uuid4())
            row.created_at = base + timedelta(seconds=index)
            row.updated_at = base + timedelta(seconds=index)
            row.state = "working" if index < 3 else "completed"
            db.add(row)
        await db.flush()

    transport = httpx.ASGITransport(app=create_app(), client=("127.0.0.1", 50000))
    headers = {"X-Workbench-Token": settings.access_token}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get(
            f"/api/sessions/{fixture.session_id}/delegations",
            params={"limit": 100},
            headers=headers,
        )
        assert first.status_code == 200, first.text
        page = first.json()
        assert page["total"] == 106
        assert len(page["active_tasks"]) == 4
        assert any(row["objective"] == "历史委派 0" for row in page["active_tasks"])
        assert page["loaded"] == 100 and page["has_more"] is True
        first_ids = {row["id"] for row in page["tasks"]}
        assert len(first_ids) == 100

        second = await client.get(
            f"/api/sessions/{fixture.session_id}/delegations",
            params={"limit": 100, "before": page["next_before"]},
            headers=headers,
        )
        assert second.status_code == 200, second.text
        tail = second.json()
        assert tail["loaded"] == 6 and tail["has_more"] is False
        tail_ids = {row["id"] for row in tail["tasks"]}
        assert not first_ids & tail_ids
        assert len(first_ids | tail_ids) == 106


async def test_work_items_page_over_100_and_active_items_remain_visible(database, settings, monkeypatch):
    monkeypatch.setattr("agent_workbench.persistence.db.get_database", lambda: database)
    fixture = await make_mission(database)
    base = datetime.now(UTC) - timedelta(hours=2)
    active_ids = []
    async with database.transaction() as db:
        for index in range(105):
            item = WorkItemRow(
                id=uuid4(),
                mission_id=fixture.mission_id,
                session_id=fixture.session_id,
                objective=f"任务 {index}",
                background="",
                origin_kind="worker",
                origin_delegation_id=None,
                source_work_item_id=None,
                evidence_refs=[],
                idempotency_key=f"page-{index}",
                request_digest=f"{index:064d}",
                state="queued" if index < 3 else "completed",
                claimed_by_delegation_id=None,
                claim_version=0,
                max_operations=8,
                operations_used=0,
                budget_state="per_item",
                result_trust="pending",
                attempt_count=0,
                max_attempts=2,
                reuse_source_context=False,
                notify_main_on_completion=False,
                created_at=base + timedelta(seconds=index),
                updated_at=base + timedelta(seconds=index),
            )
            db.add(item)
            if index < 3:
                active_ids.append(str(item.id))
        await db.flush()

    transport = httpx.ASGITransport(app=create_app(), client=("127.0.0.1", 50000))
    headers = {"X-Workbench-Token": settings.access_token}
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        first = await client.get(
            f"/api/missions/{fixture.mission_id}/work-items",
            params={"limit": 100},
            headers=headers,
        )
        assert first.status_code == 200, first.text
        page = first.json()
        assert page["total"] == 105
        assert page["loaded"] == 100
        assert page["has_more"] is True
        assert page["next_before"]
        first_ids = {row["id"] for row in page["work_items"]}
        assert len(first_ids) == 100
        assert {row["id"] for row in page["active_work_items"]} == set(active_ids)

        second = await client.get(
            f"/api/missions/{fixture.mission_id}/work-items",
            params={"limit": 100, "before": page["next_before"]},
            headers=headers,
        )
        assert second.status_code == 200, second.text
        tail = second.json()
        assert tail["loaded"] == 5 and tail["has_more"] is False
        tail_ids = {row["id"] for row in tail["work_items"]}
        assert len(tail_ids) == 5
        assert not first_ids & tail_ids
        assert first_ids | tail_ids == {row["id"] for row in page["work_items"] + tail["work_items"]}
        assert set(active_ids) <= tail_ids
