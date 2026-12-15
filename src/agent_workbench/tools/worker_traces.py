"""Main uses the same process projection as Worker and the console."""

from uuid import UUID

from langchain.tools import ToolRuntime
from langchain_core.tools import tool

from agent_workbench.agent.context import RunContext
from agent_workbench.contracts.worker_traces import TraceQuery
from agent_workbench.domain.worker_traces import TraceScope, query_traces
from agent_workbench.persistence.tables import RunRow, SessionRow


async def read_traces(box, query: TraceQuery) -> str:
    async with box.db.session() as db:
        session = await db.get(SessionRow, box.session_id)
        run = await db.get(RunRow, box.run_id)
        if not session or session.owner_id != box.settings.owner_id or session.status == "deleted" or not run or run.session_id != session.id:
            raise ValueError("trace_scope_unavailable")
        page = await query_traces(db, box.settings, TraceScope(session.id, run.mission_id, run.id), query)
        return page.model_dump_json()


@tool
async def list_worker_traces(runtime: ToolRuntime[RunContext], query: str = "", cursor: str | None = None,
                             limit: int = 10) -> str:
    """发现当前任务的 Worker 目标、执行身份和状态。按需下钻过程，不代表目标已满足。"""
    return await read_traces(runtime.context.toolbox, TraceQuery(query=query, cursor=cursor, limit=limit))


@tool
async def search_worker_traces(runtime: ToolRuntime[RunContext], query: str, delegation_id: str | None = None,
                               work_item_id: str | None = None, cursor: str | None = None, limit: int = 10) -> str:
    """检索其他 Worker 看过但未上报的过程/失败/反证及有界原件正文。空页带游标须续查；命中后 read_artifact 回读依据。"""
    return await read_traces(runtime.context.toolbox, TraceQuery(action="search", query=query,
        delegation_id=UUID(delegation_id) if delegation_id else None,
        work_item_id=UUID(work_item_id) if work_item_id else None, cursor=cursor, limit=limit))


@tool
async def get_worker_trace(runtime: ToolRuntime[RunContext], delegation_id: str, step_refs: list[str] | None = None,
                            cursor: str | None = None, limit: int = 10, include_detail: bool = False) -> str:
    """读取 Worker 的有界步骤与来源，step_refs 最多五条。工具正文以 Artifact 为准，不把截断历史当全文。"""
    return await read_traces(runtime.context.toolbox, TraceQuery(action="get", delegation_id=UUID(delegation_id),
        step_refs=step_refs or [], cursor=cursor, limit=limit, include_detail=include_detail))


WORKER_TRACE_TOOLS = [list_worker_traces, search_worker_traces, get_worker_trace]
