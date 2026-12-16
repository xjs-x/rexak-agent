"""Executor 客户端：控制端唯一的远端调用入口。

设计要点：
- 实现 `ExecutorClient` Protocol（BUILD PLAN 附录 A）；
- 使用**两个独立连接池**：控制面（提交/查询/取消）与数据面（输出/工件下载）分离，
  避免一个长输出下载把取消接口堵死（§8.7、ACCEPTANCE A12）；
- 连接失败 -> `ExecutorConnectionError`（基础设施故障），**不是**工具的阴性结论；
- `submit` 的传输异常**不能吞掉 operation_id**：调用方先按 ID 查询再决定后续（§8.5）。
"""

from __future__ import annotations

import asyncio
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable
from uuid import UUID

import httpx

from agent_workbench.config.settings import Settings, get_settings
from agent_workbench.contracts.tool import (
    CancelReceipt,
    ExecutorCapabilities,
    ExecutorHealth,
    JobReceipt,
    JobSnapshot,
    OutputPage,
)
from agent_workbench.execution.tunnel import SshTunnel, TunnelUnavailable


class ExecutorConnectionError(RuntimeError):
    """基础设施故障：隧道/网络/服务不可达。**副作用不确定**。"""


class ExecutorRejected(RuntimeError):
    """执行岛**明确拒绝**了本次提交（4xx，例如参数校验失败、范围拒绝）。

    这个区分很重要：
    - 拒绝 => 操作**确定没有执行**（`execution_certainty=not_applied`）；
    - 连接失败 => 操作**可能已经执行**（`uncertain`），必须先查询再决定。

    把两者混为"失败"会导致要么误报副作用、要么漏掉真实副作用。
    """

    def __init__(self, message: str, *, status_code: int, code: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class ExecutorProtocolError(RuntimeError):
    """协议不兼容或响应结构非法。控制端**不默认远端一定支持**（§8.6）。"""


@runtime_checkable
class ExecutorClient(Protocol):
    async def execution_input_file(self, envelope: dict[str, Any], path: Path) -> dict[str, Any]: ...
    async def execution_skill_package(self, payload: dict[str, Any]) -> dict[str, Any]: ...
    async def capabilities(self) -> ExecutorCapabilities: ...

    async def health(self) -> ExecutorHealth: ...

    async def submit(self, operation: dict[str, Any]) -> JobReceipt: ...

    async def get_job(self, job_id: UUID) -> JobSnapshot: ...

    async def read_output(
        self, job_id: UUID, cursor: str | None, *, stream: str = "stdout", limit: int = 65536
    ) -> OutputPage: ...

    async def cancel(self, job_id: UUID, request_id: UUID) -> CancelReceipt: ...

    async def read_events(self, after: int) -> dict[str, Any]: ...

    async def download_artifact(
        self, job_id: UUID, name: str, *, offset: int = 0, limit: int = 1_048_576
    ) -> tuple[bytes, dict[str, str]]: ...

    # ---- 执行子协议（旧执行端未实现时抛 ExecutorProtocolError，能力检查先行）----

    async def execution_sync_control(self, payload: dict[str, Any]) -> dict[str, Any]: ...

    async def execution_submit(self, envelope: dict[str, Any]) -> dict[str, Any]: ...

    async def execution_operation(self, operation_id: str) -> dict[str, Any]: ...

    async def execution_resources(
        self, *, session_id: str, limit: int = 50, offset: int = 0, kind: str | None = None
    ) -> dict[str, Any]: ...

    async def execution_resource(self, resource_id: str) -> dict[str, Any]: ...

    async def execution_output(
        self,
        resource_id: str,
        *,
        stream: str = "stdout",
        cursor: str | None = None,
        limit: int = 16384,
        view: str = "stream",
        max_lines: int | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]: ...

    async def execution_raw_output(
        self, resource_id: str, *, session_id: str, stream: str = "stdout",
        offset: int = 0, limit: int = 262144,
    ) -> dict[str, Any]: ...

    async def execution_events(self, *, after: int, limit: int = 200) -> dict[str, Any]: ...

    async def execution_environment(self, tool_names: list[str] | None = None) -> dict[str, Any]: ...


class HttpExecutorClient:
    """基于 HTTPX 的实现，经 SSH 隧道访问执行岛。"""

    def __init__(
        self,
        tunnel: SshTunnel,
        *,
        token: str | None = None,
        settings: Settings | None = None,
        expected_protocol_version: int = 1,
        expected_executor_id: str | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._tunnel = tunnel
        self._token = token or self._settings.executor_token
        self._expected_protocol_version = expected_protocol_version
        self._expected_executor_id = expected_executor_id or self._settings.executor_id
        self._control: httpx.AsyncClient | None = None
        self._data: httpx.AsyncClient | None = None
        self._preflight: ExecutorCapabilities | None = None
        self._capabilities_checked_at: float = 0.0
        self._capabilities_ttl_seconds: float = 30.0
        self._workspace_root_cache: dict[str, str] = {}
        self._rebind_lock = asyncio.Lock()
        self._capabilities_lock = asyncio.Lock()
        self._rebind_epoch: int = 0

    # ---------------- 生命周期 ----------------

    async def start(self) -> None:
        base_url = await self._tunnel.ensure()
        headers = {"Authorization": f"Bearer {self._token}"}
        self._control = httpx.AsyncClient(
            base_url=base_url,
            headers=headers,
            trust_env=False,
            timeout=httpx.Timeout(30.0, connect=10.0),
            limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
        )
        # 数据面独立连接池与更长超时：大输出下载不得影响取消/状态查询
        self._data = httpx.AsyncClient(
            base_url=base_url,
            headers=headers,
            trust_env=False,
            timeout=httpx.Timeout(300.0, connect=10.0),
            limits=httpx.Limits(max_connections=4, max_keepalive_connections=2),
        )

    async def close(self) -> None:
        for client in (self._control, self._data):
            if client is not None:
                await client.aclose()
        self._control = None
        self._data = None

    @property
    def _c(self) -> httpx.AsyncClient:
        if self._control is None:
            raise ExecutorConnectionError("客户端未启动：请先 await start()")
        return self._control

    @property
    def _d(self) -> httpx.AsyncClient:
        if self._data is None:
            raise ExecutorConnectionError("客户端未启动：请先 await start()")
        return self._data

    # ---------------- 基础请求 ----------------

    async def _request(
        self,
        method: str,
        path: str,
        *,
        data_client: bool = False,
        params: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> httpx.Response:
        client = self._d if data_client else self._c
        try:
            response = await client.request(
                method, path, params=params, json=json_body, timeout=timeout
            )
        except (httpx.TransportError, httpx.TimeoutException) as exc:
            # A failed TCP connect to our local forwarded port cannot have
            # dispatched the request. Other mutation transport failures may
            # have reached Executor and must be reconciled by operation ID.
            before_connect = isinstance(exc, (httpx.ConnectError, httpx.ConnectTimeout))
            if method.upper() != "GET" and not before_connect:
                raise ExecutorConnectionError(f"执行请求响应不确定：{type(exc).__name__}: {exc}") from exc
            # The stale SSH listener is gone after Kali is recreated. Rebind
            # once; a POST is retried only for a definite connect failure.
            try:
                await self._rebind(failed_client=client)
            except TunnelUnavailable as tunnel_error:
                raise ExecutorConnectionError(
                    f"执行岛不可达：{type(exc).__name__}: {exc}；重建隧道失败：{tunnel_error}"
                ) from exc
            try:
                response = await (self._d if data_client else self._c).request(
                    method, path, params=params, json=json_body, timeout=timeout
                )
            except (httpx.TransportError, httpx.TimeoutException) as second:
                raise ExecutorConnectionError(
                    f"执行岛不可达（重试后仍失败）：{type(second).__name__}: {second}"
                ) from second
        return response

    async def _rebind(self, *, failed_client: httpx.AsyncClient | None = None) -> None:
        """隧道重建后把已有的 HTTP 客户端重新指向新的本地端口。"""
        async with self._rebind_lock:
            if failed_client is not None and failed_client not in (self._control, self._data):
                return  # another request has already replaced the failed pool
            old_control, old_data = self._control, self._data
            self._rebind_epoch += 1
            self._preflight = None
            self._capabilities_checked_at = 0.0
            self._workspace_root_cache.clear()
            base_url = await self._tunnel.reconnect_with_backoff()
            headers = {"Authorization": f"Bearer {self._token}"}
            self._control = httpx.AsyncClient(
                base_url=base_url,
                headers=headers,
                trust_env=False,
                timeout=httpx.Timeout(30.0, connect=10.0),
                limits=httpx.Limits(max_connections=8, max_keepalive_connections=4),
            )
            self._data = httpx.AsyncClient(
                base_url=base_url,
                headers=headers,
                trust_env=False,
                timeout=httpx.Timeout(300.0, connect=10.0),
                limits=httpx.Limits(max_connections=4, max_keepalive_connections=2),
            )
            for client in (old_control, old_data):
                if client is not None:
                    await client.aclose()

    @staticmethod
    def _raise_for_status(response: httpx.Response, *, context: str) -> None:
        if response.status_code in {401, 403}:
            raise ExecutorConnectionError(
                f"{context}：执行岛拒绝鉴权（HTTP {response.status_code}）"
            )
        if response.status_code == 503:
            raise ExecutorConnectionError(
                f"{context}：执行岛不可用（HTTP 503）：{response.text[:200]}"
            )
        if 400 <= response.status_code < 500:
            # 明确拒绝：远端**没有**执行该操作
            try:
                payload = response.json()
            except ValueError:
                payload = None
            code = payload.get("code") if isinstance(payload, dict) else None
            raise ExecutorRejected(
                f"{context} 被拒绝（HTTP {response.status_code}）：{response.text[:400]}",
                status_code=response.status_code,
                code=code if isinstance(code, str) else None,
            )
        if response.status_code >= 500:
            raise ExecutorProtocolError(
                f"{context} 失败（HTTP {response.status_code}）：{response.text[:400]}"
            )

    # ---------------- 协议方法 ----------------

    async def health(self) -> ExecutorHealth:
        response = await self._request("GET", "/health")
        self._raise_for_status(response, context="健康检查")
        return ExecutorHealth.model_validate(response.json())

    async def capabilities(self, *, force_refresh: bool = False) -> ExecutorCapabilities:
        """能力预检。不兼容时返回**明确阻碍**，不默认远端一定支持。"""
        async with self._capabilities_lock:
            now = time.monotonic()
            if (
                not force_refresh
                and self._preflight is not None
                and (now - self._capabilities_checked_at) < self._capabilities_ttl_seconds
            ):
                return self._preflight
            caps: ExecutorCapabilities | None = None
            epoch = self._rebind_epoch
            for _attempt in range(2):
                epoch = self._rebind_epoch
                response = await self._request("GET", "/capabilities")
                self._raise_for_status(response, context="能力预检")
                payload = response.json()
                details = payload.get("details") or {}
                execution = details.get("execution") if isinstance(details, dict) else None
                if not isinstance(execution, dict):
                    execution = {}
                caps = ExecutorCapabilities.model_validate(
                    {
                        "executor_id": payload["executor_id"],
                        "service_version": payload["service_version"],
                        "protocol_version": payload["protocol_version"],
                        "boot_id": payload["boot_id"],
                        "started_at": payload["started_at"],
                        "browser_available": payload["browser_available"],
                        "browser_version": payload.get("browser_version"),
                        "http_available": payload["http_available"],
                        "command_available": payload["command_available"],
                        "interpreter": payload.get("interpreter"),
                        "filesystem_available": payload["filesystem_available"],
                        "network_isolation": payload.get("network_isolation", "unavailable"),
                        "capabilities_version": payload.get("capabilities_version", "1"),
                        "body_modes": list(payload.get("body_modes") or ["raw", "json"]),
                        "execution_mode": str(
                            execution.get("execution_mode")
                            or details.get("execution_mode")
                            or "disabled"
                        ),
                        "execution_runtime_versions": [
                            int(item)
                            for item in (execution.get("execution_runtime_versions") or [])
                            if isinstance(item, (int, str)) and str(item).isdigit()
                        ],
                        "execution": {
                            key: value
                            for key, value in execution.items()
                            if isinstance(key, str)
                        },
                    }
                )
                if caps.protocol_version != self._expected_protocol_version:
                    raise ExecutorProtocolError(
                        "执行岛协议版本不兼容："
                        f"期望 {self._expected_protocol_version}，实际 {caps.protocol_version}"
                    )
                if self._expected_executor_id and caps.executor_id != self._expected_executor_id:
                    raise ExecutorProtocolError(
                        f"执行岛身份不匹配：期望 {self._expected_executor_id}，实际 {caps.executor_id}"
                    )
                if self._rebind_epoch == epoch:
                    break
            assert caps is not None
            if self._rebind_epoch == epoch:
                if self._preflight is not None and caps.boot_id != self._preflight.boot_id:
                    self._workspace_root_cache.clear()
                self._preflight = caps
                self._capabilities_checked_at = time.monotonic()
            return caps

    def cached_workspace_root(self, boot_id: str) -> str | None:
        return self._workspace_root_cache.get(boot_id)

    def store_workspace_root(self, boot_id: str, workspace_root: str) -> None:
        if boot_id and workspace_root:
            self._workspace_root_cache[boot_id] = workspace_root

    # ---------------- 执行子协议 ----------------

    async def execution_sync_control(self, payload: dict[str, Any]) -> dict[str, Any]:
        response = await self._request("POST", "/execution/v1/control", json_body=payload)
        self._raise_for_status(response, context="会话控制同步")
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("控制同步返回了无效响应")
        return data

    async def execution_submit(self, envelope: dict[str, Any]) -> dict[str, Any]:
        """提交执行操作。**传输不确定**时抛 ExecutorConnectionError，调用方按 operation_id 核对。"""
        response = await self._request("POST", "/execution/v1/operations", json_body=envelope)
        self._raise_for_status(
            response, context=f"执行操作 operation_id={envelope.get('operation_id')}"
        )
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("执行操作返回了无效响应")
        return data

    async def execution_operation(self, operation_id: str) -> dict[str, Any]:
        response = await self._request("GET", f"/execution/v1/operations/{operation_id}")
        self._raise_for_status(response, context=f"查询执行操作 {operation_id}")
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("操作查询返回了无效响应")
        return data

    async def execution_resources(
        self, *, session_id: str, limit: int = 50, offset: int = 0, kind: str | None = None
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"session_id": session_id, "limit": limit, "offset": offset}
        if kind:
            params["kind"] = kind
        response = await self._request("GET", "/execution/v1/resources", params=params)
        self._raise_for_status(response, context="资源列表")
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("资源列表返回了无效响应")
        return data

    async def execution_resource(self, resource_id: str) -> dict[str, Any]:
        response = await self._request("GET", f"/execution/v1/resources/{resource_id}")
        self._raise_for_status(response, context=f"资源状态 {resource_id}")
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("资源状态返回了无效响应")
        return data

    async def execution_output(
        self,
        resource_id: str,
        *,
        stream: str = "stdout",
        cursor: str | None = None,
        limit: int = 16384,
        view: str = "stream",
        max_lines: int | None = None,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "stream": stream,
            "cursor": cursor,
            "limit": limit,
            "view": view,
        }
        if max_lines is not None:
            params["max_lines"] = max_lines
        if session_id:
            params["session_id"] = session_id
        response = await self._request(
            "GET",
            f"/execution/v1/resources/{resource_id}/output",
            data_client=True,
            params=params,
        )
        self._raise_for_status(response, context=f"资源输出 {resource_id}")
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("资源输出返回了无效响应")
        return data

    async def execution_raw_output(
        self, resource_id: str, *, session_id: str, stream: str = "stdout",
        offset: int = 0, limit: int = 262144,
    ) -> dict[str, Any]:
        from agent_workbench.contracts.execution_runtime import RawOutputSnapshot

        response = await self._request("GET", f"/execution/v1/resources/{resource_id}/raw-output",
                                       data_client=True, params={"session_id": session_id,
                                       "stream": stream, "offset": offset, "limit": limit})
        self._raise_for_status(response, context="原始输出快照")
        return RawOutputSnapshot.model_validate(response.json()).model_dump(mode="json")

    async def execution_events(self, *, after: int, limit: int = 200) -> dict[str, Any]:
        response = await self._request(
            "GET", "/execution/v1/events", params={"after": after, "limit": limit}
        )
        self._raise_for_status(response, context="读取执行事件")
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("执行事件返回了无效响应")
        return data

    async def execution_environment(self, tool_names: list[str] | None = None) -> dict[str, Any]:
        response = await self._request("GET", "/execution/v1/environment", params={"tool_names": tool_names or []})
        self._raise_for_status(response, context="环境发现")
        data = response.json()
        if not isinstance(data, dict):
            raise ExecutorProtocolError("环境发现返回了无效响应")
        return data

    async def execution_input_file(self, envelope: dict[str, Any], path: Path) -> dict[str, Any]:
        from agent_workbench.contracts.execution_runtime import InputFileArguments, OperationReceipt

        value = InputFileArguments.model_validate(envelope["arguments"])

        async def chunks():
            with path.open("rb") as source:
                while chunk := await asyncio.to_thread(source.read, 262144):
                    yield chunk

        try:
            response = await self._d.put(
                f"/execution/v1/input-files/{envelope['operation_id']}", content=chunks(),
                headers={"Content-Type": "application/octet-stream",
                         "X-Execution-Envelope": json.dumps(envelope, ensure_ascii=True)},
                timeout=300,
            )
        except (httpx.TransportError, httpx.TimeoutException, OSError) as exc:
            raise ExecutorConnectionError(f"附件交付结果不确定：{type(exc).__name__}") from exc
        self._raise_for_status(response, context="原始附件交付")
        try:
            receipt = OperationReceipt.model_validate(response.json()).model_dump(mode="json")
        except ValueError as exc:
            raise ExecutorProtocolError("附件交付返回了非法回执；需按原操作身份核对") from exc
        result = receipt.get("input_file") or {}
        if (receipt["operation_id"] != envelope["operation_id"] or receipt["status"] != "succeeded"
                or result.get("sha256") != value.sha256 or result.get("byte_size") != value.byte_size
                or result.get("relative_path") != value.relative_path
                or result.get("attachment_id") != str(value.attachment_id)
                or result.get("worker_workspace_id") != (str(value.worker_workspace_id) if value.worker_workspace_id else None)
                or result.get("session_id") != envelope["session_id"]):
            raise ExecutorProtocolError("附件交付回执与请求不一致")
        return receipt

    async def execution_skill_package(self, payload: dict[str, Any]) -> dict[str, Any]:
        response = await self._request("PUT", "/execution/v1/skill-packages", json_body=payload, data_client=True)
        self._raise_for_status(response, context="技能包同步")
        data = response.json()
        if not isinstance(data, dict) or data.get("package_hash") != payload.get("package_hash"):
            raise ExecutorProtocolError("技能包返回了无效响应")
        return data

    async def probe_target(self, url: str, scope: dict[str, Any]) -> dict[str, Any]:
        """让执行岛报告目标实际解析与连接结果。"""
        response = await self._request(
            "POST", "/target-probe", json_body={"url": url, "scope": scope}
        )
        self._raise_for_status(response, context="目标连通性检查")
        payload = response.json()
        if not isinstance(payload, dict):
            raise ExecutorProtocolError("目标连通性检查返回了无效响应")
        return payload

    async def submit(self, operation: dict[str, Any]) -> JobReceipt:
        """提交任务。

        传输异常时**不吞 operation_id**：抛出的异常文本包含 operation_id，
        调用方必须先 `get_job` 查询再决定后续（§8.5）。
        """
        operation_id = operation.get("operation_id")
        response = await self._request("POST", "/jobs", json_body=operation)
        if response.status_code == 409:
            raise ExecutorProtocolError(f"执行岛报告 operation 冲突：{response.text[:300]}")
        self._raise_for_status(response, context=f"提交任务 operation_id={operation_id}")
        payload = response.json()
        return JobReceipt(
            job_id=UUID(payload["job_id"]),
            operation_id=UUID(payload["operation_id"]),
            state=payload["state"],
            accepted_at=datetime.fromisoformat(payload["accepted_at"]).astimezone(UTC),
            deduplicated=bool(payload.get("deduplicated", False)),
        )

    async def get_job(self, job_id: UUID) -> JobSnapshot:
        response = await self._request("GET", f"/jobs/{job_id}")
        self._raise_for_status(response, context=f"查询 job={job_id}")
        return JobSnapshot.model_validate(_snapshot_payload(response.json()))

    async def read_output(
        self,
        job_id: UUID,
        cursor: str | None,
        *,
        stream: str = "stdout",
        limit: int = 65536,
    ) -> OutputPage:
        # 走数据面连接池：长输出不阻塞控制面（取消/状态查询）
        response = await self._request(
            "GET",
            f"/jobs/{job_id}/output",
            data_client=True,
            params={"cursor": cursor, "stream": stream, "limit": limit},
        )
        self._raise_for_status(response, context=f"读取输出 job={job_id}")
        payload = response.json()
        return OutputPage(
            job_id=UUID(payload["job_id"]),
            cursor=payload.get("cursor"),
            next_cursor=payload.get("next_cursor"),
            stream=payload.get("stream", stream),
            text=payload.get("text", ""),
            byte_count=int(payload.get("byte_count", 0)),
            eof=bool(payload.get("eof", False)),
            truncated=bool(payload.get("truncated", False)),
        )

    async def cancel(self, job_id: UUID, request_id: UUID) -> CancelReceipt:
        response = await self._request(
            "POST", f"/jobs/{job_id}/cancel", json_body={"request_id": str(request_id)}
        )
        self._raise_for_status(response, context=f"取消 job={job_id}")
        payload = response.json()
        return CancelReceipt(
            job_id=UUID(payload["job_id"]),
            request_id=UUID(payload["request_id"]),
            state=payload["state"],
            process_confirmed_exited=bool(payload.get("process_confirmed_exited", False)),
        )

    async def read_events(self, after: int) -> dict[str, Any]:
        response = await self._request("GET", "/events", params={"after": after})
        self._raise_for_status(response, context="读取远端事件")
        return response.json()

    async def download_artifact(
        self, job_id: UUID, name: str, *, offset: int = 0, limit: int = 1_048_576
    ) -> tuple[bytes, dict[str, str]]:
        response = await self._request(
            "GET",
            f"/artifacts/{job_id}/{name}",
            data_client=True,
            params={"offset": offset, "limit": limit},
        )
        self._raise_for_status(response, context=f"下载工件 {name}")
        headers = {
            "sha256": response.headers.get("X-Artifact-Sha256", ""),
            "size": response.headers.get("X-Artifact-Size", "0"),
            "offset": response.headers.get("X-Chunk-Offset", "0"),
        }
        return response.content, headers


def _snapshot_payload(raw: dict[str, Any]) -> dict[str, Any]:
    """把 Executor 的响应映射为控制端契约。

    `state` 值域在两侧一致（选版时已核对），这里只做字段裁剪而不是猜测。
    """
    return {
        "job_id": raw["job_id"],
        "operation_id": raw["operation_id"],
        "kind": raw.get("kind", "unknown"),
        "state": raw["state"],
        "exit_code": raw.get("exit_code"),
        "output_cursor": raw.get("output_cursor"),
        "byte_count": int(raw.get("byte_count", 0)),
        "truncated": bool(raw.get("truncated", False)),
        "started_at": raw.get("started_at"),
        "finished_at": raw.get("finished_at"),
        "last_heartbeat_at": raw.get("last_heartbeat_at"),
        "cancel_requested": bool(raw.get("cancel_requested", False)),
        "pid": raw.get("pid"),
        "pid_start_ticks": raw.get("pid_start_ticks"),
        "worker_boot_id": raw.get("worker_boot_id"),
        "error": (
            {
                "code": raw["error_code"],
                "message": raw.get("error_message") or "",
                "retryable": raw.get("error_code")
                not in {"scope_denied", "operation_conflict", "tls_certificate_error"},
            }
            if raw.get("error_code")
            else None
        ),
    }


async def wait_for_terminal(
    client: ExecutorClient,
    job_id: UUID,
    *,
    poll_interval: float = 1.0,
    timeout_seconds: float | None = None,
) -> JobSnapshot:
    """有界轮询到终态。

    **模型侧不应密集轮询**（§8.3）：本函数主要供控制面的同步等待使用
    （例如交互阈值内的短任务）。长任务应走事件唤醒。
    """
    deadline = (
        None if timeout_seconds is None else asyncio.get_running_loop().time() + timeout_seconds
    )
    terminal = {"succeeded", "failed", "cancelled", "unknown"}
    while True:
        snapshot = await client.get_job(job_id)
        if snapshot.state in terminal:
            return snapshot
        if deadline is not None and asyncio.get_running_loop().time() > deadline:
            return snapshot
        await asyncio.sleep(poll_interval)
