"""Real Worker diagnostic persistence in the isolated PostgreSQL fixture."""

import os
import shutil
import subprocess

import pytest
from sqlalchemy.engine import make_url

from agent_workbench.config.settings import REPO_ROOT

pytestmark = pytest.mark.integration


async def test_worker_diagnostic_really_persists_in_isolated_database(database):
    env = {**os.environ, "REXAK_TEST_DATABASE_URL": make_url(database.settings.database_url).set(drivername="postgresql").render_as_string(hide_password=False)}
    import asyncio

    node = shutil.which("node")
    assert node is not None
    result = await asyncio.to_thread(subprocess.run,
        [node, "--import", "tsx", "--test", "--test-name-pattern", "diagnostic", "test/model-provider.test.ts"],
        cwd=REPO_ROOT / "worker", env=env, capture_output=True, text=True, encoding="utf-8", timeout=45)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "# SKIP" not in result.stdout
    assert "fail 0" in result.stdout

