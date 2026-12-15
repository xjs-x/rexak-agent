"""Read-only hashes; no record bodies, identifiers or credentials are exported."""

import json
import sys
from pathlib import Path

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from agent_workbench.config.settings import get_settings

cfg = get_settings()
result = {}
with psycopg.connect(
    make_url(cfg.database_url).set(drivername="postgresql").render_as_string(hide_password=False),
    options="-c default_transaction_read_only=on", connect_timeout=5,
) as connection:
    result["run_statuses"] = dict(connection.execute(
        "SELECT status,count(*) FROM app.runs GROUP BY status").fetchall())
    assert not any(v for k, v in result["run_statuses"].items()
                   if k not in {"completed", "failed", "cancelled", "paused"}), "Active run blocks deployment"
    for table, projection, key in [
        ("sessions", "to_jsonb(t)-'execution_mode'", "id"),
        ("runs", "to_jsonb(t)#-'{config_snapshot,execution_mode}'", "id"),
        ("commands", "to_jsonb(t)", "id"), ("artifacts", "to_jsonb(t)", "id"),
        ("tool_operations", "to_jsonb(t)", "operation_id"),
    ]:
        result[table] = connection.execute(sql.SQL(
            "SELECT count(*),md5(coalesce(string_agg(md5(({})::text),'' ORDER BY {}::text),'')) FROM app.{} t"
        ).format(sql.SQL(projection), sql.Identifier(key), sql.Identifier(table))).fetchone()
    for schema, table in [
        ("agent_checkpoint", "checkpoints"), ("agent_checkpoint", "checkpoint_blobs"),
        ("agent_checkpoint", "checkpoint_writes"),
    ]:
        result[schema + "." + table] = connection.execute(sql.SQL(
            "SELECT count(*),md5(coalesce(string_agg(md5(to_jsonb(t)::text),'' ORDER BY md5(to_jsonb(t)::text)),'')) FROM {}.{} t"
        ).format(sql.Identifier(schema), sql.Identifier(table))).fetchone()
Path(sys.argv[1]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Read-only preservation fingerprints captured")
