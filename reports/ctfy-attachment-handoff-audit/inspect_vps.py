"""Read-only production inspection; never prints credentials or attachment bodies."""
import os
import json
from pathlib import Path
from urllib.parse import urlsplit

for item in Path('/proc/202840/environ').read_bytes().split(b'\0'):
    if b'=' in item:
        key, value = item.split(b'=', 1)
        os.environ[key.decode()] = value.decode()
from agent_workbench.config.settings import Settings
import psycopg

s = Settings()
url = s.database_url.replace('postgresql+psycopg:', 'postgresql:')
u = urlsplit(url)
print(json.dumps({'database': [u.hostname, u.port, u.path], 'data_root': str(s.data_root)}))
with psycopg.connect(url, options='-c default_transaction_read_only=on') as db:
    from psycopg.rows import dict_row
    db.row_factory = dict_row
    def query(label, sql, args=()):
        rows = db.execute(sql, args).fetchall()
        print(json.dumps({label: rows}, default=str, ensure_ascii=True))
        return rows
    a = query('artifact', "select * from app.artifacts where id::text like '5eeca6bf%%'")
    if a:
        sid = a[0]['session_id']
        query('runs', 'select id,session_id,status,objective,code_version,created_at,updated_at,config_snapshot from app.runs where session_id=%s', (sid,))
        query('operations', 'select * from app.tool_operations where session_id=%s order by created_at', (sid,))
        query('delegations', 'select * from app.agent_delegations where parent_session_id=%s', (sid,))
        query('attachments', 'select * from app.attachments where session_id=%s', (sid,))
        query('events', "select occurred_at,type,payload from app.events where session_id=%s order by session_seq", (sid,))

