"""Read-model test with in-memory response doubles. No server or DB."""
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest

from agent_workbench.api import routes
from agent_workbench.contracts.models import SessionSnapshotRead
from agent_workbench.persistence import db
from agent_workbench.persistence.tables import FindingRow, SessionRow


@pytest.mark.asyncio
async def test_snapshot_keeps_revision_for_the_reader(monkeypatch):
    session_id = UUID(int=7)
    record = FindingRow(id=UUID(int=8), session_id=session_id, title="归档记录", category="other",
                        revision=12, status="candidate", weakness_kind="unclassified")
    parent = SessionRow(id=session_id, title="档案", status="active")
    session = AsyncMock()
    session.scalar.return_value = None

    def result_for(query):
        result = Mock()
        table = query.column_descriptions[0]["entity"]
        if table is SessionRow:
            result.scalar_one_or_none.return_value = parent
        result.scalars.return_value.all.return_value = [record] if table is FindingRow else []
        result.all.return_value = []
        return result

    @asynccontextmanager
    async def fixture_session():
        yield session

    session.execute.side_effect = result_for
    monkeypatch.setattr(db, "get_database", lambda: SimpleNamespace(session=fixture_session))
    monkeypatch.setattr(routes, "latest_seq", AsyncMock(return_value=2))
    auth = Mock()
    monkeypatch.setattr(routes, "get_auth", lambda: auth)
    request = Mock()
    data = await routes.session_snapshot(session_id, request)
    auth.require_session.assert_called_once_with(request)
    view = SessionSnapshotRead.model_validate(data).model_dump(mode="json")
    assert view["findings"][0]["revision"] == 12
    assert view["findings"][0]["verification_id"] is None
    assert view["findings"][0]["status"] == "candidate"
