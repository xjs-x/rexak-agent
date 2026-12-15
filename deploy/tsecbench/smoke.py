"""Read-only service checks inside a synthetic hosted container."""

import asyncio
import json

from agent_workbench.config.settings import get_settings
from agent_workbench.tsecbench.checks import executor_status


async def main() -> None:
    from scripts.start_workbench import worker_ready

    result = await executor_status()
    if (
        result.get("status") != "PASS"
        or not result.get("command_available")
        or not result.get("browser_available")
    ):
        raise RuntimeError("Executor identity/capability smoke failed")
    if not await asyncio.to_thread(worker_ready, get_settings()):
        raise RuntimeError("Shared Worker smoke failed")
    print(json.dumps({"executor": result, "worker": "PASS", "model_calls": 0, "platform_calls": 0}))


if __name__ == "__main__":
    asyncio.run(main())
