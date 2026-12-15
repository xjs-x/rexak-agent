"""Official SDK resource-only server, deliberately without a tools capability."""

import asyncio

from mcp import types
from mcp.server.lowlevel import Server
from mcp.server.lowlevel.helper_types import ReadResourceContents
from mcp.server.stdio import stdio_server
from pydantic import AnyUrl

server = Server("resource-only-fixture")


@server.list_resources()
async def resources():
    return [types.Resource(uri=AnyUrl("fixture://resource-only"), name="Reference")]


@server.list_resource_templates()
async def templates():
    return []


@server.read_resource()
async def read_resource(uri):
    if str(uri) != "fixture://resource-only":
        raise ValueError("unknown resource")
    return [ReadResourceContents("RESOURCE_ONLY_OK", mime_type="text/plain")]


async def main():
    async with stdio_server() as (read, write):
        await server.run(read, write, server.create_initialization_options())


if __name__ == "__main__":
    asyncio.run(main())
