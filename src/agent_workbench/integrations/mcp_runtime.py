"""Task-owned SDK sessions; the owner task also closes its AnyIO contexts.

Only transport lifetime is managed here. Operation admission, replay and unknown
outcomes remain in the existing domain, and no RPC is retried by this module.
"""

import asyncio
import contextlib
import weakref
from itertools import count
from uuid import UUID

import httpx
import structlog
from mcp.shared.exceptions import McpError

from agent_workbench.integrations.mcp import configuration, connection, definition_hash

log = structlog.get_logger(__name__)
_pools = weakref.WeakKeyDictionary()
_generations = count(1)
RECHECK_SECONDS = 30


class ManagedClient:
    def __init__(self, actor, server, generation):
        self.actor, self.server, self.generation = actor, server, generation
        self.ready = asyncio.get_running_loop().create_future()
        self.stop = asyncio.Event()
        self.failure = None
        self.task = asyncio.create_task(self.hold(), name=f"mcp-session:{server.id}")

    async def live(self):
        from agent_workbench.persistence.tables import AgentDelegationRow, MissionRow, RunRow

        configured = next((item for item in configuration(self.actor.settings).servers if item.id == self.server.id), None)
        if configured is None or not configured.enabled or configured != self.server:
            return False
        async with self.actor.db.session() as db:
            if getattr(self.actor, "execution_delegation_id", None):
                worker = await db.get(AgentDelegationRow, UUID(str(self.actor.execution_delegation_id)))
                if not worker or worker.cancel_requested or worker.state in {"completed", "failed", "cancelled", "rejected"}:
                    return False
                mission_id = worker.mission_id
                run_id = worker.parent_run_id
            else:
                run_id = self.actor.run_id
                run = await db.get(RunRow, run_id)
                if not run or run.status not in {"running", "waiting_tool"}:
                    return False
                mission_id = run.mission_id
            if mission_id:
                mission = await db.get(MissionRow, mission_id)
                return bool(mission and mission.status == "active")
            run = await db.get(RunRow, run_id)
            return bool(run and run.status == "running")

    async def hold(self):
        try:
            async with connection(self.server, self.actor.settings) as client:
                self.ready.set_result(client)
                while not self.stop.is_set():
                    try:
                        await asyncio.wait_for(self.stop.wait(), RECHECK_SECONDS)
                    except TimeoutError:
                        if not await self.live():
                            break
        except BaseException as exc:
            self.failure = exc
            if not self.ready.done():
                self.ready.set_exception(ConnectionError(f"MCP initialize failed: {type(exc).__name__}"))
            log.info("mcp_session_closed", server=self.server.id, error_type=type(exc).__name__)
            if not isinstance(exc, Exception):
                raise

    async def close(self):
        self.stop.set()
        await asyncio.gather(self.task, return_exceptions=True)


class ClientPool:
    def __init__(self):
        self.clients = {}
        self.generation = 0

    async def get(self, actor, server):
        owner = str(getattr(actor, "execution_delegation_id", None)
                    or getattr(actor, "execution_run_id", None) or actor.run_id)
        key = (server.id, owner, definition_hash(server.model_dump(mode="json")))
        for old in list(self.clients):
            if old[:2] == key[:2] and old != key:
                await self.clients.pop(old).close()
        holder = self.clients.get(key)
        if holder is None or holder.task.done():
            self.generation = next(_generations)
            holder = self.clients[key] = ManagedClient(actor, server, self.generation)
            def retire(_task):
                if self.clients.get(key) is holder:
                    del self.clients[key]
            holder.task.add_done_callback(retire)
        client = await asyncio.shield(holder.ready)
        if holder.task.done():
            raise ConnectionError("MCP session closed; rediscover before a new call") from holder.failure
        return holder, client

    async def close(self):
        holders = list(self.clients.values())
        self.clients.clear()
        await asyncio.gather(*(item.close() for item in holders))


def pool() -> ClientPool:
    loop = asyncio.get_running_loop()
    if loop not in _pools:
        _pools[loop] = ClientPool()
    return _pools[loop]


async def close_clients():
    current = _pools.pop(asyncio.get_running_loop(), None)
    if current is not None:
        await current.close()


async def invalidate(client):
    for holder in list(pool().clients.values()):
        if holder.ready.done() and not holder.ready.cancelled() and holder.ready.exception() is None and holder.ready.result() is client:
            await holder.close()


@contextlib.asynccontextmanager
async def managed_connection(actor, server):
    holder, client = await pool().get(actor, server)
    try:
        yield client, {"connection_generation": holder.generation, "connection_lifetime": "agent_scope"}
    except (McpError, httpx.HTTPError, ConnectionError, asyncio.CancelledError):
        await holder.close()
        raise
