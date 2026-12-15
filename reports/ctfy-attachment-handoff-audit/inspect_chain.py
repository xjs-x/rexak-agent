"""Read-only byte and runtime evidence, excluding challenge contents."""
import os, json, hashlib, subprocess
from pathlib import Path
for item in Path('/proc/202840/environ').read_bytes().split(b'\0'):
    if b'=' in item:
        k,v=item.split(b'=',1); os.environ[k.decode()]=v.decode()
from agent_workbench.config.settings import Settings
from agent_workbench.evidence.artifacts import ArtifactStore
import psycopg
from psycopg.rows import dict_row
s=Settings(); store=ArtifactStore(s)
sid='b22157a2-9100-452f-acc6-17734401c63d'
wid='0694a77a-e415-5785-bd42-e3a75bc4ed71'
out={}
with psycopg.connect(s.database_url.replace('postgresql+psycopg:','postgresql:'), options='-c default_transaction_read_only=on', row_factory=dict_row) as db:
    def q(sql,args=()): return db.execute(sql,args).fetchall()
    rows=q("select * from app.artifacts where id::text like '5eeca6bf%%'")
    a=rows[0]; raw=store.read_bytes(a['relative_key']); payload=json.loads(raw)
    st=payload['structuredContent']; text=json.loads(payload['content'][0]['text'])
    b=st['content'].encode('utf-8')
    out['bomb']={'artifact':a, 'wrapper_keys':list(payload), 'structured_keys':list(st), 'filename':st['filename'], 'encoding':st['encoding'], 'declared_size':st['size'], 'decoded_size':len(b), 'decoded_sha256':hashlib.sha256(b).hexdigest(), 'wrapper_size':len(raw), 'wrapper_hash_valid':hashlib.sha256(raw).hexdigest()==a['sha256'], 'text_structured_equal':st==text, 'xml_complete':None}
    import xml.etree.ElementTree as ET
    out['bomb']['xml_complete']=ET.fromstring(b).tag=='project'
    out['worker_requests']=q('select request_id,task_id,phase,payload from ultra_worker.requests where request_id=%s',(wid,))
    out['worker_events']=q('select sequence,role,message,created_at from ultra_worker.visible_events where request_id=%s order by sequence',(wid,))
    # Summarize reads, never echo evidence file bodies.
    out['reads']=q('select * from app.delegation_evidence_reads where delegation_id=%s',(wid,))
    out['context_manifests']=[]
    for row in q("select payload from app.events where session_id=%s and type='context.selected' order by session_seq limit 2",(sid,)):
        aid=row['payload'].get('manifest_artifact_id')
        if aid:
            ar=q('select relative_key from app.artifacts where id=%s',(aid,))[0]
            out['context_manifests'].append(json.loads(store.read_bytes(ar['relative_key'])))
out['files']={}
for root in ['src/agent_workbench','worker/src','worker/dist','executor/src/workbench_executor']:
    for p in Path(root).rglob('*'):
        if p.is_file() and p.suffix in {'.py','.ts','.js','.json'} and '__pycache__' not in str(p):
            out['files'][str(p)]=hashlib.sha256(p.read_bytes()).hexdigest()
out['cwd']={str(pid):str(Path(f'/proc/{pid}/cwd').resolve()) for pid in [202840,202842,202886]}
print(json.dumps(out,default=str,ensure_ascii=True))
