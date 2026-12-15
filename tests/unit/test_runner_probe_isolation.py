"""Infrastructure waits must not occupy unrelated run admission."""
import asyncio
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from agent_workbench.runtime.runner import AgentRunner


@pytest.mark.parametrize("mode", ["slow", "error", "normal"])
async def test_probe_isolated_from_run_admission(mode):
    runner: Any = object.__new__(AgentRunner)
    runner._settings = SimpleNamespace(runner_max_concurrent_runs=2, job_wakeup_interval_seconds=0)
    runner._db = SimpleNamespace(start=AsyncMock(), close=AsyncMock())
    runner._stopping = False
    started, admitted = asyncio.Event(), asyncio.Event()
    active = 0
    peak = 0

    async def probe():
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        started.set()
        try:
            if mode == "slow":
                await asyncio.Event().wait()
            if mode == "error":
                raise TimeoutError("authoritative query unavailable")
        finally:
            active -= 1

    async def poll():
        await asyncio.Event().wait()

    async def candidates(**kwargs):
        if kwargs.get("only_cancelling"):
            return []
        return [SimpleNamespace(id=ident)]

    async def step(**kwargs):
        await started.wait()
        admitted.set()
        runner.request_stop()

    ident = uuid4()
    runner._probe_waiting_runs = probe
    runner._poll_delegations = poll
    runner._candidate_runs = candidates
    runner._pausing_runs = AsyncMock(return_value=[])
    runner.step = step
    await asyncio.wait_for(runner._serve_sessions(poll_interval=0.001), timeout=2)
    assert admitted.is_set()
    assert peak == 1 and active == 0
    runner._db.close.assert_awaited_once()
