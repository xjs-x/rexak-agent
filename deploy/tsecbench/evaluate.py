"""Headless caller of the existing serial evaluation flow."""

from __future__ import annotations

import asyncio
import signal
import threading
from typing import cast

from agent_workbench.tsecbench.config import load_config
from agent_workbench.tsecbench.launcher import evaluate_serial
from agent_workbench.tsecbench.platform import SdkPlatformClient
from agent_workbench.tsecbench.workbench_api import HttpWorkbenchApi, WorkbenchApiError


async def evaluate() -> int:
    config = load_config()
    config.require_ready()
    stop = threading.Event()
    loop = asyncio.get_running_loop()
    current_run: str | None = None
    cancel_task: asyncio.Task | None = None

    async def cancel_current() -> None:
        if current_run is not None:
            async with HttpWorkbenchApi(config) as api:
                await api.cancel_run(current_run)

    def request_stop() -> None:
        nonlocal cancel_task
        stop.set()
        if current_run is not None and cancel_task is None:
            cancel_task = loop.create_task(cancel_current())

    def emit(kind: str, value: object) -> None:
        nonlocal current_run
        if kind == "session":
            current_run = cast(tuple[str, str], value)[1]
            if stop.is_set():
                request_stop()
        print(f"{kind}: {value}", flush=True)

    for signum in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(signum, request_stop)
    async with SdkPlatformClient(config) as client:
        rows = await client.list_challenges()
    codes = [row.unique_code for row in rows if not row.is_completed]
    try:
        outcomes = await evaluate_serial(config, codes, stop, emit)
    finally:
        if cancel_task is not None:
            try:
                await cancel_task
            except WorkbenchApiError as exc:
                print(f"Hosted cancellation needs review ({type(exc).__name__})", flush=True)
                raise
    return int(
        stop.is_set()
        or len(outcomes) != len(codes)
        or any(
            not outcome.settled or outcome.outcome in {"failed", "blocked", "cancelled"}
            for outcome in outcomes
        )
    )


if __name__ == "__main__":
    raise SystemExit(asyncio.run(evaluate()))
