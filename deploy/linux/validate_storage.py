"""Retain a synthetic Artifact, checkpoint and Store probe across restarts.

This creates no Run, Job, target, tool execution or external model request.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from uuid import NAMESPACE_URL, uuid5

import psycopg
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import empty_checkpoint
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.store.postgres.aio import AsyncPostgresStore

from agent_workbench.config.settings import Settings
from agent_workbench.evidence.artifacts import ArtifactStore
from agent_workbench.persistence.bootstrap import (
    open_checkpointer_connection,
    open_store_connection,
)

PROBE_ID = uuid5(NAMESPACE_URL, "rexak-agent-deployment-artifact")
THREAD_ID = "rexak-agent-deployment-storage-probe"
CONTENT = "部署持久化验收：合成 UTF-8 工件，无外部目标。\n".encode()


async def check(*, verify_only: bool) -> None:
    settings = Settings()
    store = ArtifactStore(settings)
    if not verify_only:
        artifact = store.write_bytes(CONTENT, media_type="text/plain", captured_by="deployment-probe")
        with psycopg.connect(settings.database_url.replace("postgresql+psycopg:", "postgresql:")) as db:
            db.execute(
                "INSERT INTO app.artifacts "
                "(id,sha256,byte_size,media_type,relative_key,sensitivity,availability,truncated,"
                "captured_at,protected,summary) VALUES (%s,%s,%s,%s,%s,'internal','available',"
                "false,%s,true,'Synthetic deployment probe; no Run or target') "
                "ON CONFLICT (id) DO NOTHING",
                (PROBE_ID, artifact.sha256, artifact.byte_size, artifact.media_type,
                 artifact.relative_key, artifact.captured_at),
            )
    with psycopg.connect(settings.database_url.replace("postgresql+psycopg:", "postgresql:")) as db:
        row = db.execute(
            "SELECT sha256,relative_key FROM app.artifacts WHERE id=%s", (PROBE_ID,)
        ).fetchone()
        assert row is not None
        assert store.verify(row[1], row[0]) and store.read_bytes(row[1]) == CONTENT
        runs = db.execute("SELECT count(*) FROM app.runs").fetchone()
        assert runs is not None and runs[0] == 0
    config: RunnableConfig = {"configurable": {"thread_id": THREAD_ID, "checkpoint_ns": ""}}
    async with open_checkpointer_connection(settings) as connection:
        saver = AsyncPostgresSaver(connection)
        if not verify_only and await saver.aget_tuple(config) is None:
            checkpoint = empty_checkpoint()
            checkpoint["channel_values"] = {"deployment_probe": row[0]}
            checkpoint["channel_versions"] = {"deployment_probe": "1"}
            await saver.aput(
                config, checkpoint, {"source": "input", "step": 0, "parents": {}},
                {"deployment_probe": "1"},
            )
        saved = await saver.aget_tuple(config)
        assert saved is not None and saved.checkpoint["channel_values"]["deployment_probe"] == row[0]
    async with open_store_connection(settings) as connection:
        memory = AsyncPostgresStore(connection)
        if not verify_only:
            await memory.aput(("deployment_validation",), "probe", {"sha256": row[0]})
        item = await memory.aget(("deployment_validation",), "probe")
        assert item is not None and item.value["sha256"] == row[0]
    report = {
        "artifact_id": str(PROBE_ID), "sha256": row[0], "relative_key": row[1],
        "artifact_database_reference": "PASS", "artifact_bytes_and_hash": "PASS",
        "checkpoint": "PASS", "store": "PASS", "real_runs": 0,
        "mode": "verify_only" if verify_only else "initialize_and_verify",
    }
    target = settings.data_root / "validation"
    target.mkdir(mode=0o700, exist_ok=True)
    (target / "storage-probe.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-only", action="store_true")
    asyncio.run(check(verify_only=parser.parse_args().verify_only))
