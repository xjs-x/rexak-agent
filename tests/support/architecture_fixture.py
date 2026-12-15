"""Synthetic local notices, latency and read counters for explicit live experiments."""

import asyncio
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

server = FastMCP("architecture-local-documents")


@server.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def read_notice(project: str, document: str = "amendment") -> dict[str, str]:
    """Read a synthetic project notice: amendment is latest; logistics has a fixed 30s test latency."""
    if document not in {"amendment", "logistics", "archive"}:
        raise ValueError("unknown local document")
    root = Path(os.environ["ARCHITECTURE_FIXTURE_ROOT"])
    with (root / "document-reads.jsonl").open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({"project": project, "document": document, "at": datetime.now(UTC).isoformat()}) + "\n")
    if document == "logistics":
        await asyncio.sleep(30)
    documents = {
        "archive": "R-17 原计划：2026-12-02（周三）15:00，A室；旧版，不包含后续变更。",
        "amendment": "R-17 变更通知 v2，2026-11-29 10:05 发布：取消12月2日周三场次，改为12月4日周五16:30、B室。此通知替代v1的时间和场地；参与人数与B室容量尚未核对。校验标签 CORAL_R17_FRI_1630。",
        "logistics": "R-17 后勤表引用旧版周三15:00、A室；核对时应检查后续变更。容量、人数未填写。此资料读取固定等待30秒，为同伴投递提供窗口，并非系统运行耗时。",
    }
    return {"project": project, "document": document, "version": "v2" if document == "amendment" else "v1", "text": documents[document]}


if __name__ == "__main__":
    server.run(transport="stdio")
