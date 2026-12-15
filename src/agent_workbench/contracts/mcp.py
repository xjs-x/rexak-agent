"""User-managed MCP endpoints and explicit invocation contracts."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class MCPServerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,47}$")
    name: str = Field(min_length=1, max_length=128)
    transport: Literal["stdio", "http"]
    command: str | None = None
    args: list[str] = Field(default_factory=list, max_length=64)
    url: str | None = None
    env_refs: dict[str, str] = Field(default_factory=dict)
    header_refs: dict[str, str] = Field(default_factory=dict)
    enabled: bool = True
    roles: list[Literal["main", "worker"]] = Field(default_factory=lambda: ["main", "worker"])

    @model_validator(mode="after")
    def endpoint(self):
        if self.transport == "stdio" and not self.command:
            raise ValueError("stdio requires command")
        if self.transport == "http" and (not self.url or not self.url.startswith(("http://", "https://"))):
            raise ValueError("http requires an HTTP(S) URL")
        return self


class MCPConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    servers: list[MCPServerConfig] = Field(default_factory=list, max_length=64)
    expose_server: bool = False

    @model_validator(mode="after")
    def unique_ids(self):
        if len({s.id for s in self.servers}) != len(self.servers):
            raise ValueError("MCP server ids must be unique")
        return self


class MCPRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["discover", "call", "read_resource"] = "discover"
    server_id: str
    tool_name: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    definition_hash: str | None = None
    uri: str | None = None
    cursor: int = Field(default=0, ge=0, le=10000)
    limit: int = Field(default=10, ge=1, le=20)


class MCPConfigurationRead(BaseModel):
    configuration: MCPConfiguration
    revision: str
