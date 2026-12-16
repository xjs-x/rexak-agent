"""Authenticated task-bound Pi Operations callback."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import UUID

from fastapi import APIRouter, Request

from agent_workbench.config.settings import Settings, get_settings
from agent_workbench.contracts.worker_tools import WorkerToolRequest
from agent_workbench.domain.worker_tools import WorkerToolService, authenticate_worker_tool_request
from agent_workbench.execution.client import HttpExecutorClient
from agent_workbench.execution.tunnel import SshTunnel
from agent_workbench.persistence.db import get_database

router = APIRouter()


@dataclass(slots=True)
class _PoolEntry:
    config_key: tuple[object, ...]
    tunnel: SshTunnel
    client: HttpExecutorClient
    in_use: int = 0
    retired: bool = False

    async def close(self) -> None:
        try:
            await self.client.close()
        finally:
            await self.tunnel.close()


class WorkerExecutorPool:
    """API 进程内按配置复用的 SSH + Executor 连接池；配置变化时不打断在途请求。"""

    def __init__(self) -> None:
        self._lock: asyncio.Lock | None = None
        self._active: _PoolEntry | None = None
        self._retired: list[_PoolEntry] = []

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    @staticmethod
    def _config_key(settings: Settings) -> tuple[object, ...]:
        return (
            settings.executor_host,
            settings.executor_port,
            settings.executor_user,
            str(settings.executor_ssh_key),
            str(settings.executor_known_hosts),
            settings.executor_remote_port,
            settings.executor_local_port,
            settings.executor_token,
            settings.executor_id,
        )

    @asynccontextmanager
    async def borrow(self, settings: Settings) -> AsyncIterator[HttpExecutorClient]:
        lock = self._get_lock()
        key = self._config_key(settings)
        to_close: list[_PoolEntry] = []
        async with lock:
            entry = self._active
            if entry is not None and entry.config_key != key:
                entry.retired = True
                if entry.in_use == 0:
                    to_close.append(entry)
                else:
                    self._retired.append(entry)
                self._active = None
                entry = None
            for idx, stale in enumerate(to_close):
                try:
                    await stale.close()
                except Exception:
                    self._retired.extend(to_close[idx + 1:])
                    raise
            if entry is None:
                tunnel = SshTunnel(settings)
                client = HttpExecutorClient(
                    tunnel, settings=settings, expected_executor_id=settings.executor_id
                )
                try:
                    await client.start()
                except Exception:
                    await client.close()
                    await tunnel.close()
                    raise
                entry = _PoolEntry(config_key=key, tunnel=tunnel, client=client)
                self._active = entry
            entry.in_use += 1
        try:
            yield entry.client
        finally:
            close_now: _PoolEntry | None = None
            async with lock:
                entry.in_use = max(0, entry.in_use - 1)
                if entry.retired and entry.in_use == 0:
                    if entry in self._retired:
                        self._retired.remove(entry)
                    close_now = entry
            if close_now is not None:
                await close_now.close()

    async def close_all(self) -> None:
        lock = self._get_lock()
        async with lock:
            entries = list(self._retired)
            self._retired.clear()
            if self._active is not None:
                entries.append(self._active)
                self._active = None
        for entry in entries:
            await entry.close()


@router.post("/api/internal/delegations/{delegation_id}/tools", include_in_schema=False)
async def worker_tools(delegation_id: UUID, value: WorkerToolRequest, request: Request):
    settings = get_settings()
    token = request.headers.get("Authorization", "").removeprefix("Bearer ")
    authenticate_worker_tool_request(settings, delegation_id, value, token)
    pool: WorkerExecutorPool | None = getattr(request.app.state, "worker_executor_pool", None)
    if pool is None or value.tool == "work_item" or value.phase == "finish":
        return await WorkerToolService(get_database(), settings).handle(
            delegation_id, value, token
        )
    async with pool.borrow(settings) as client:
        return await WorkerToolService(get_database(), settings, executor=client).handle(
            delegation_id, value, token
        )
