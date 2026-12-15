from pathlib import Path
from datetime import datetime as dt
import sys,json
root=Path(sys.argv[1])/'reports'
cases=json.loads((root/'architecture-upgrade/live-r1/live-results.json').read_text('utf8'))['cases']
rows=[]
for c in cases:
 for role in ('source','target'):
  val=c[role]; d=val['delegation']; metrics=[m['metric'] for m in val['metrics']]
  start,end=map(dt.fromisoformat,[d['created_at'],d['updated_at']])
  elapsed=(end-start).total_seconds()
  calls=sum(m['duration_ms'] for m in metrics)/1000
  lead=(dt.fromisoformat(metrics[0]['started_at'])-start).total_seconds()
  tail=(end-dt.fromisoformat(metrics[-1]['started_at'])).total_seconds()-metrics[-1]['duration_ms']/1000
  row=dict(case=c['case'],role=role,n=len(metrics),lifetime_s=elapsed,model_s=calls,ratio=calls/elapsed,lead_s=lead,tail_s=tail)
  rows.append(row)
print(rows)
print(sum(r['model_s'] for r in rows)/sum(r['lifetime_s'] for r in rows))
Path('history.json').write_text(json.dumps(rows,indent=1),'utf8')