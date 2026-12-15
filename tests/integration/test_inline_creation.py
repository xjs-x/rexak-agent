"""PostgreSQL checks for atomic inline creation and legacy scheduling."""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from sqlalchemy import func, select

from agent_workbench.domain import work_item_channel, work_item_inline
from agent_workbench.domain.missions import request_mission_workers_cancel
from agent_workbench.persistence.tables import AgentDelegationRow, MissionRow, RunRow, WorkItemRow
from agent_workbench.runtime.work_items import reserve_attempt
from tests.integration.test_work_items import (
    _create_t2,
    _delegation,
    attempt_settings,
    make_mission,
    patch_transport,
    worker_call,
)
from tests.integration.test_work_items import (
    isolate_work_items as isolate_work_items,
)

pytestmark = pytest.mark.integration


async def test_legacy_create_can_be_reserved_before_activate(database, settings, monkeypatch):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    created = await _create_t2(database, settings, fixture)
    item_id = UUID(created["work_item"]["id"])
    attempt_id = await reserve_attempt(database, attempt_settings(settings), item_id)
    assert attempt_id is not None
    async with database.transaction() as db:
        item = await db.get(WorkItemRow, item_id)
        item.claim_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    rejected = await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="late-activate", arguments={"action": "activate", "work_item_id": str(item_id)})
    assert rejected["ok"] is False
    async with database.session() as db:
        assert await db.scalar(select(func.count()).select_from(AgentDelegationRow).where(
            AgentDelegationRow.work_item_id == item_id)) == 1


async def test_inline_create_is_invisible_until_binding_commits(database, settings, monkeypatch):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    async with database.transaction() as db:
        mission = await db.get(MissionRow, fixture.mission_id)
        mission.operations_budget = 96
        mission.operations_allocated = 0
    reached = asyncio.Event()
    resume = asyncio.Event()
    original = work_item_inline.activate
    item_ids = []

    async def pause_before_binding(db, **kwargs):
        item_ids.append(kwargs["work_item_id"])
        reached.set()
        await resume.wait()
        return await original(db, **kwargs)

    monkeypatch.setattr(work_item_inline, "activate", pause_before_binding)
    pending = asyncio.create_task(_create_t2(database, settings, fixture,
        call_id="atomic-create", start_inline=True))
    try:
        await asyncio.wait_for(reached.wait(), 10)
        assert await reserve_attempt(database, attempt_settings(settings), item_ids[0]) is None
    finally:
        resume.set()
    created = await pending
    assert created["ok"] and created["work_item"]["state"] == "running"
    item_id = UUID(created["work_item"]["id"])
    assert all(value is None for value in await asyncio.gather(*[
        reserve_attempt(database, attempt_settings(settings), item_id) for _ in range(4)]))
    replay = await _create_t2(database, settings, fixture, call_id="atomic-create", start_inline=True)
    assert not replay["created"] and replay["attempt_id"] == created["attempt_id"]
    async with database.session() as db:
        attempts = (await db.scalars(select(AgentDelegationRow).where(
            AgentDelegationRow.work_item_id == item_id))).all()
        assert len(attempts) == 1 and attempts[0].authorization_snapshot["inline_attempt"]
        assert attempts[0].context_id == (await db.get(AgentDelegationRow, fixture.worker_id)).context_id
    conflict = await _create_t2(database, settings, fixture, call_id="atomic-create", start_inline=False)
    assert conflict["ok"] is False
    rolled_back = await _create_t2(database, settings, fixture, call_id="second-inline", start_inline=True)
    assert rolled_back["ok"] is False
    async with database.session() as db:
        assert await db.scalar(select(func.count()).select_from(WorkItemRow).where(
            WorkItemRow.mission_id == fixture.mission_id)) == 1
        mission = await db.get(MissionRow, fixture.mission_id)
        assert mission.operations_allocated == created["work_item"]["max_operations"]
    for action in ("deactivate", "finish"):
        result = await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="step",
            call_id=action, arguments={"action": action, "work_item_id": str(item_id), "summary": "done"})
        assert result["ok"]
        replay = await _create_t2(database, settings, fixture, call_id="atomic-create", start_inline=True)
        assert replay["ok"] and "attempt_id" not in replay
    async with database.session() as db:
        assert (await db.get(AgentDelegationRow, fixture.worker_id)).state == "working"


async def test_two_hosts_cannot_activate_same_item(database, settings, monkeypatch):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    async with database.transaction() as db:
        second = _delegation(await db.get(MissionRow, fixture.mission_id),
            await db.get(RunRow, fixture.first_run_id), fixture.session_id, "second host")
        db.add(second)
        await db.flush()
        second_id = second.id
    created = await _create_t2(database, settings, fixture, claim=False)
    item_id = UUID(created["work_item"]["id"])
    results = await asyncio.gather(*[
        worker_call(database, settings, host, tool="work_item", phase="step", call_id="compete",
            arguments={"action": "activate", "work_item_id": str(item_id)})
        for host in (fixture.worker_id, second_id)])
    assert sum(value["ok"] for value in results) == 1
    assert await reserve_attempt(database, attempt_settings(settings), item_id) is None
    async with database.session() as db:
        assert await db.scalar(select(func.count()).select_from(AgentDelegationRow).where(
            AgentDelegationRow.work_item_id == item_id)) == 1


async def test_mission_closing_during_inline_creation_does_not_deadlock(database, settings, monkeypatch):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    entered = asyncio.Event()
    closing = asyncio.Event()
    original = work_item_channel._mission_for

    async def pause_before_mission_lock(db, row, *, lock=False):
        await original(db, row)
        entered.set()
        await closing.wait()
        return await original(db, row, lock=lock)

    monkeypatch.setattr(work_item_channel, "_mission_for", pause_before_mission_lock)

    async def close_mission():
        await entered.wait()
        async with database.transaction() as db:
            mission = await db.get(MissionRow, fixture.mission_id, with_for_update=True)
            mission.status = "completing"
            closing.set()
            await request_mission_workers_cancel(db, mission)

    result, _ = await asyncio.wait_for(asyncio.gather(
        _create_t2(database, settings, fixture, start_inline=True), close_mission()), 15)
    assert result["ok"] is False
    async with database.session() as db:
        assert await db.scalar(select(func.count()).select_from(WorkItemRow).where(
            WorkItemRow.mission_id == fixture.mission_id)) == 0
        assert (await db.get(AgentDelegationRow, fixture.worker_id)).cancel_requested


async def test_cancelled_work_cannot_be_released(database, settings, monkeypatch):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    created = await _create_t2(database, settings, fixture)
    item_id = created["work_item"]["id"]
    for action in ("cancel", "release"):
        result = await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="step",
            call_id=action, arguments={"action": action, "work_item_id": item_id})
    assert result["ok"] is False
    assert await reserve_attempt(database, attempt_settings(settings), UUID(item_id)) is None


@pytest.mark.parametrize("inline", [False, True])
async def test_revoked_host_is_rechecked_in_write_transaction(database, settings, monkeypatch, inline):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    entered, resume = asyncio.Event(), asyncio.Event()
    original = work_item_channel._authorized_host

    async def pause(db, cfg, row):
        entered.set()
        await resume.wait()
        return await original(db, cfg, row)

    monkeypatch.setattr(work_item_channel, "_authorized_host", pause)
    pending = asyncio.create_task(_create_t2(database, settings, fixture, start_inline=inline))
    await asyncio.wait_for(entered.wait(), 10)
    async with database.transaction() as db:
        row = await db.get(AgentDelegationRow, fixture.worker_id, with_for_update=True)
        row.cancel_requested = True
        row.state = "cancel_requested"
    resume.set()
    result = await pending
    assert result["ok"] is False
    async with database.session() as db:
        assert await db.scalar(select(func.count()).select_from(WorkItemRow).where(
            WorkItemRow.mission_id == fixture.mission_id)) == 0
        assert (await db.get(MissionRow, fixture.mission_id)).status == "active"


@pytest.mark.parametrize("pair", [("session", "mission"), ("mission", "item"), ("item", "attempt")])
async def test_legacy_sql_lock_orders_form_real_cycles(database, settings, monkeypatch, pair):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    created = await _create_t2(database, settings, fixture, start_inline=True)
    from agent_workbench.persistence.tables import SessionRow
    resources = {"session": (SessionRow, fixture.session_id), "mission": (MissionRow, fixture.mission_id),
        "item": (WorkItemRow, UUID(created["work_item"]["id"])),
        "attempt": (AgentDelegationRow, UUID(created["attempt_id"]))}
    first, second = asyncio.Event(), asyncio.Event()

    async def take(order, own, peer):
        async with database.transaction() as db:
            await db.get(*resources[order[0]], with_for_update=True)
            own.set()
            await peer.wait()
            await db.get(*resources[order[1]], with_for_update=True, populate_existing=True)

    results = await asyncio.wait_for(asyncio.gather(take(pair, first, second),
        take(pair[::-1], second, first), return_exceptions=True), 15)
    assert sum("deadlock detected" in str(result) for result in results) == 1


async def test_work_item_cancel_waits_for_unresolved_leaf(database, settings, monkeypatch, tmp_path):
    from agent_workbench.persistence.tables import ToolOperationRow
    from tests.support.pi_executor import PiFakeExecutor
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    fake = PiFakeExecutor(tmp_path)
    fake.hang = True
    created = await _create_t2(database, settings, fixture, start_inline=True)
    item_id = UUID(created["work_item"]["id"])
    for phase in ["begin", "step"]:
        await worker_call(database, settings, fixture.worker_id, tool="bash", phase=phase,
            call_id="pending", step=1 if phase == "step" else 0,
            arguments={"command": "sleep 30", "action": "bash"}, work_item_id=item_id,
            executor=fake, service_settings={"ultra_worker_execution_enabled": True})
    result = await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="cancel-pending", arguments={"action": "cancel", "work_item_id": str(item_id)})
    assert result["ok"] and result["work_item"]["state"] == "running"
    async with database.transaction() as db:
        attempt = await db.get(AgentDelegationRow, UUID(created["attempt_id"]))
        assert attempt.state == "cancel_requested"
        leaves = (await db.scalars(select(ToolOperationRow).where(
            ToolOperationRow.execution_context["agent_delegation_id"].astext == str(attempt.id)))).all()
        for leaf in leaves:
            leaf.status = "cancelled"
    result = await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="cancel-settled", arguments={"action": "cancel", "work_item_id": str(item_id)})
    assert result["ok"] and result["work_item"]["state"] == "cancelled"


@pytest.mark.parametrize("scenario", ["reserve_complete", "consume_activate", "finish_cancel"])
async def test_real_entries_share_lock_order_and_settle_consistently(database, settings, monkeypatch, scenario):
    from agent_workbench.domain.agent_delegations import DelegationManager
    from agent_workbench.domain.missions import decide
    from agent_workbench.domain.worker_tools import _consume_work_item_operation
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    created = await _create_t2(database, settings, fixture, start_inline=scenario != "reserve_complete")
    item_id = UUID(created["work_item"]["id"])
    gate = asyncio.Event()

    async def call(action):
        await gate.wait()
        return await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="step",
            call_id=action, arguments={"action": action, "work_item_id": str(item_id), "summary": "done"})

    async def complete():
        await gate.wait()
        async with database.transaction() as db:
            run = await db.get(RunRow, fixture.first_run_id)
            await decide(db, run=run, action="complete", reason="done", decision_ref="complete")

    async def consume():
        await gate.wait()
        async with database.transaction() as db:
            await work_item_channel.work_items._lock_mission(db, fixture.mission_id)
            attempt = await db.get(AgentDelegationRow, UUID(created["attempt_id"]))
            await _consume_work_item_operation(db, attempt)

    async def cancel_attempt():
        await gate.wait()
        return await DelegationManager(database, settings, fixture.session_id, fixture.first_run_id).cancel(UUID(created["attempt_id"]))

    async def reserve():
        await gate.wait()
        return await reserve_attempt(database, attempt_settings(settings), item_id)

    choices = {"reserve_complete": (reserve, complete), "consume_activate": (consume, lambda: call("activate")),
        "finish_cancel": (lambda: call("finish"), cancel_attempt)}
    from sqlalchemy import event
    held, contender = asyncio.Event(), asyncio.Event()
    original_lock = work_item_channel.work_items._lock_mission
    owner = None

    async def hold_scope(db, mission_id):
        nonlocal owner
        mission = await original_lock(db, mission_id)
        if owner is None:
            owner = asyncio.current_task()
            held.set()
            await asyncio.wait_for(contender.wait(), 10)
        return mission

    def observe(_connection, _cursor, statement, _parameters, _context, _many):
        if held.is_set() and asyncio.current_task() is not owner and "FOR UPDATE" in statement and "sessions" in statement:
            contender.set()

    monkeypatch.setattr(work_item_channel.work_items, "_lock_mission", hold_scope)
    event.listen(database.engine.sync_engine, "before_cursor_execute", observe)
    try:
        first = asyncio.create_task(choices[scenario][0]())
        gate.set()
        await asyncio.wait_for(held.wait(), 10)
        second = asyncio.create_task(choices[scenario][1]())
        await asyncio.wait_for(asyncio.gather(first, second), 15)
    finally:
        event.remove(database.engine.sync_engine, "before_cursor_execute", observe)
    async with database.session() as db:
        item = await db.get(WorkItemRow, item_id)
        attempts = (await db.scalars(select(AgentDelegationRow).where(AgentDelegationRow.work_item_id == item_id))).all()
        assert len(attempts) <= 1
        if scenario == "consume_activate":
            assert item.state == "running" and item.operations_used == 1 and len(attempts) == 1
        elif scenario == "finish_cancel":
            assert item.state in {"completed", "cancelled"}
            assert attempts[0].state == item.state
        else:
            assert (await db.get(MissionRow, fixture.mission_id)).status == "completing"
            assert all(attempt.cancel_requested for attempt in attempts)


async def test_normal_release_remains_schedulable(database, settings, monkeypatch):
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    created = await _create_t2(database, settings, fixture)
    item_id = UUID(created["work_item"]["id"])
    released = await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="step",
        call_id="release-normal", arguments={"action": "release", "work_item_id": str(item_id)})
    assert released["ok"] and released["work_item"]["state"] == "queued"
    assert await reserve_attempt(database, attempt_settings(settings), item_id) is not None


async def test_work_item_settle_phase_is_rejected(database, settings, monkeypatch):
    from agent_workbench.contracts.errors import ApiError
    fixture = await make_mission(database)
    patch_transport(database, monkeypatch)
    with pytest.raises(ApiError, match="step"):
        await worker_call(database, settings, fixture.worker_id, tool="work_item", phase="settle",
            call_id="wrong-phase", arguments={"action": "create", "objective": "invalid"})
