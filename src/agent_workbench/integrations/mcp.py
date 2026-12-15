"""Official MCP SDK sessions and bounded discovery; operation replay lives elsewhere."""

import contextlib
import hashlib
import json
import threading
from datetime import timedelta

import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

from agent_workbench.config.secrets import EnvSecretStore
from agent_workbench.contracts.mcp import MCPConfiguration

configuration_lock = threading.RLock()


def config_path(settings):
    return settings.data_root / "settings" / "mcp.json"


def configuration(settings) -> MCPConfiguration:
    path = config_path(settings)
    return MCPConfiguration.model_validate_json(path.read_text(encoding="utf-8")) if path.exists() else MCPConfiguration()


def definition_hash(value) -> str:
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def save_configuration(settings, config: MCPConfiguration, expected_revision: str) -> str:
    with configuration_lock:
        if definition_hash(configuration(settings).model_dump(mode="json")) != expected_revision:
            raise ValueError("mcp_configuration_changed")
        path = config_path(settings)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(config.model_dump_json(indent=2), encoding="utf-8")
        temporary.replace(path)
    return definition_hash(config.model_dump(mode="json"))


def server_grants(settings, role: str) -> dict[str, str]:
    return {s.id: definition_hash(s.model_dump(mode="json")) for s in configuration(settings).servers if s.enabled and role in s.roles}


@contextlib.asynccontextmanager
async def connection(server, settings):
    secrets = EnvSecretStore(settings.secret_store_path)
    failure = None
    async with contextlib.AsyncExitStack() as stack:
        if server.transport == "stdio":
            # The SDK itself inherits only its platform allowlist. Add no Controller secrets.
            env = {name: secrets.resolve(ref) for name, ref in server.env_refs.items()}
            env.setdefault("PYTHONIOENCODING", "utf-8")
            env.setdefault("PYTHONUTF8", "1")
            streams = await stack.enter_async_context(stdio_client(StdioServerParameters(
                command=server.command, args=server.args, env=env)))
            read, write = streams
        else:
            http_client = await stack.enter_async_context(httpx.AsyncClient(
                headers={name: secrets.resolve(ref) for name, ref in server.header_refs.items()}, timeout=60, trust_env=False))
            streams = await stack.enter_async_context(streamable_http_client(server.url, http_client=http_client))
            read, write = streams[:2]
        client = await stack.enter_async_context(ClientSession(read, write, read_timeout_seconds=timedelta(seconds=60)))
        await client.initialize()
        try:
            yield client
        except Exception as exc:
            # Close SDK task groups before rethrowing application validation errors,
            # so AnyIO does not wrap an ordinary definition mismatch in an ExceptionGroup.
            failure = exc
    if failure is not None:
        raise failure


async def discover(client, server) -> dict:
    async def pages(method, field):
        rows, cursor, seen = [], None, set()
        while True:
            page = await method(cursor=cursor)
            rows.extend(getattr(page, field))
            cursor = page.nextCursor
            if cursor is None:
                return rows
            if cursor in seen or len(rows) > 10000:
                raise ValueError("mcp_discovery_cursor_or_size_limit")
            seen.add(cursor)

    # Missing resource capability is distinct from an empty successful discovery.
    caps = client.get_server_capabilities()
    tools = await pages(client.list_tools, "tools") if caps and caps.tools else []
    resources = await pages(client.list_resources, "resources") if caps and caps.resources else []
    templates = await pages(client.list_resource_templates, "resourceTemplates") if caps and caps.resources else []
    return {"server_id": server.id, "transport": server.transport, "status": "connected",
        "tools": [{"name": t.name, "qualified_name": f"mcp__{server.id}__{t.name}",
            "description": t.description or "", "parameters": t.inputSchema,
            "definition_hash": definition_hash({"server": server.model_dump(mode="json"), "tool": t.model_dump(mode="json")}),
            "read_only_hint": bool(t.annotations and t.annotations.readOnlyHint)} for t in tools],
        "resources": [r.model_dump(mode="json") for r in resources],
        "resource_templates": [r.model_dump(mode="json") for r in templates],
        "resources_supported": bool(caps and caps.resources)}
