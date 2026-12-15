"""Read only the authorized VPS Run's public API status, without model reasoning."""

from __future__ import annotations

import asyncio
import base64
import sys
from pathlib import Path

import asyncssh

REMOTE = """set -a
. /etc/rexak-agent/workbench.env
set +a
cd /opt/rexak-agent
.venv/bin/python -u - <<'PY'
import json,httpx
from pathlib import Path
from agent_workbench.config.settings import Settings
s=Settings(); sid='b22157a2-9100-452f-acc6-17734401c63d'
with httpx.Client(base_url='http://127.0.0.1:8770',timeout=20,trust_env=False,headers={'Authorization':'Bearer '+s.access_token}) as c:
 snap=c.get('/api/sessions/'+sid+'/snapshot'); snap.raise_for_status(); snap=snap.json()
 tools=c.get('/api/sessions/'+sid+'/tool-activity?limit=30'); tools.raise_for_status(); tools=tools.json()
 conv=c.get('/api/sessions/'+sid+'/conversation?limit=8'); conv.raise_for_status(); conv=conv.json()
 events=c.get('/api/sessions/'+sid+'/events/page?limit=100'); events.raise_for_status(); events=events.json()
 model=c.get('/api/sessions/'+sid+'/model-calls?limit=1'); model.raise_for_status(); model=model.json()
 value={'runs':[{k:x.get(k) for k in ('id','status','stop_reason','completion_reason')} for x in snap.get('runs',[])], 'tools':tools, 'assistant':[e for e in conv.get('entries',[]) if e.get('role')=='assistant'], 'tool_events':[e for e in events.get('events',[]) if e['type'] in ('tool.accepted','tool.completed','run.failed','run.recovering','run.completed')]}
 text=json.dumps(value,ensure_ascii=False,indent=2)
 Path('/var/lib/rexak-workbench/validation/autonomous-cdb-latest.json').write_text(text,encoding='utf-8')
 calls=[]
 for e in value['tool_events']:
  if e['type']!='tool.accepted': continue
  p=e['payload']; raw=p.get('request_text','')
  try:
   args=json.loads(raw or '{}')
   if p.get('tool')=='write_file': args={k:v for k,v in args.items() if k!='content'}
   raw=json.dumps(args,ensure_ascii=False)
  except ValueError: pass
  calls.append({'seq':e['session_seq'],'time':e['occurred_at'],'tool':p.get('tool'),'request':raw[:700]})
 print(json.dumps({'runs':value['runs'],'latest_model_call':model,'tools':[{k:a.get(k) for k in ('tool_name','status','started_at','job_id')} for a in tools.get('activities',[])[:8]],'calls':calls[-8:]},ensure_ascii=False,indent=2))
PY
"""


async def main() -> None:
    home = Path.home()
    async with asyncssh.connect(
        "59.110.22.46", username="root",
        client_keys=[str(home / ".ssh/rexak_tpctf_2026")],
        known_hosts=str(home / ".ssh/known_hosts"),
    ) as connection:
        encoded = base64.b64encode(REMOTE.encode()).decode()
        result = await connection.run(f"printf %s '{encoded}' | base64 -d | bash", check=True)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    asyncio.run(main())
