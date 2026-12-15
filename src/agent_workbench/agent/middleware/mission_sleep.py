"""Honor an explicit, committed Main sleep decision at a completed tool boundary."""

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import ToolMessage

from agent_workbench.agent.context import RunContext
from agent_workbench.agent.middleware.segment import completed_model_message
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.persistence.tables import MissionRow, RunRow


async def committed_sleep(database, run_id, state) -> bool:
    messages = state.get("messages") or []
    if not messages or not isinstance(messages[-1], ToolMessage):
        return False
    message = completed_model_message(state)
    if message is None:
        return False
    decisions = {call["id"] for call in message.tool_calls
        if call["name"] == "set_mission_state" and call["args"].get("action") == "sleep"}
    if not decisions:
        return False
    async with database.session() as db:
        run = await db.get(RunRow, run_id)
        mission = await db.get(MissionRow, run.mission_id) if run and run.mission_id else None
        return bool(mission and mission.status == "active" and mission.main_state == "sleeping"
            and mission.decision_run_id == run_id and mission.decision_ref in decisions)


class MissionSleepMiddleware(AgentMiddleware[AgentGraphState, RunContext]):
    @hook_config(can_jump_to=["end"])
    async def abefore_model(self, state, runtime):
        if runtime.context is None:
            return None
        box = runtime.context.toolbox
        if await committed_sleep(box.db, box.run_id, state):
            await box.assert_control_current()
            return {"jump_to": "end"}
        return None
