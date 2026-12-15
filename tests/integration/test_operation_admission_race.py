"""Reproduce competing preparations of the same external logical operation."""

import asyncio

import pytest

from agent_workbench.contracts.enums import ToolEffectClass
from agent_workbench.persistence.repositories import ToolOperationRepository
from agent_workbench.tools.operation import OperationRegistry
from tests.integration.test_ultra_delegations import make_manager

pytestmark = pytest.mark.integration


async def test_concurrent_prepare_admits_only_the_created_operation(database, settings, monkeypatch):
    manager = await make_manager(database, settings)
    barrier = asyncio.Barrier(2)
    original = ToolOperationRepository.find_by_tool_call
    lookup_count = 0

    async def both_absent(self, run_id, tool_call_id):
        nonlocal lookup_count
        found = await original(self, run_id, tool_call_id)
        lookup_count += 1
        if lookup_count <= 2:
            assert found is None
            await barrier.wait()
        return found

    monkeypatch.setattr(ToolOperationRepository, "find_by_tool_call", both_absent)

    async def prepare():
        async with database.transaction() as db:
            return await OperationRegistry(db).prepare(run_id=manager.run_id, session_id=manager.session_id,
                tool_call_id="same-call", tool_name="fixture", arguments={}, effect_class=ToolEffectClass.SIDE_EFFECTING,
                policy_revision=1, scope_revision=1)

    results = await asyncio.gather(prepare(), prepare())
    assert len({r.operation_id for r in results}) == 1
    assert sorted(r.replayed for r in results) == [False, True]
