import csv,asyncio,sys,json,time,statistics,uuid,tomllib,importlib.metadata as meta
from pathlib import Path
from types import SimpleNamespace as Box
from agent_workbench.domain.work_items import attempt_history
from agent_workbench.tools.registry import ToolSelection,build_tools
from agent_workbench.tools.catalog import is_deferred
from agent_workbench.models.context_budget import estimate_request
from agent_workbench.config.catalog import default_provider_profiles
from langchain_core.messages import HumanMessage,AIMessage,SystemMessage
from langchain_core.utils.function_calling import convert_to_openai_tool
root=Path(sys.argv[1])
out={}
class DB:
 count=0
 async def scalars(self,q):
  self.count+=1
  return Box(all=lambda:[])
async def count():
 for n in (1,100,200):
  db=DB()
  for i in range(n):assert await attempt_history(db,uuid.UUID(int=i))==[]
  out['scalars_'+str(n)]=db.count
asyncio.run(count())
tools=build_tools(ToolSelection(ultra=True))
prof=next(iter(default_provider_profiles().values()))
view=[m for i in range(240) for m in (HumanMessage(content=str(i)),AIMessage(content='本地归档记录'*20))]
for name,ts in [('registered',tools),('initial',[t for t in tools if not is_deferred(t.name)])]:
 e=estimate_request(view,SystemMessage(content='核对归档'),[convert_to_openai_tool(t) for t in ts],prof)
 raw=estimate_request(view,SystemMessage(content='核对归档'),ts,prof)
 out[name]=dict(count=len(ts),converted=e.components['tools'],raw=raw.components['tools'])
a=[]
for i in range(65):
 t=time.perf_counter()
 cloned=[m.model_copy(deep=True) for m in view]
 a.append(1000*(time.perf_counter()-t))
out['copy_ms']=statistics.median(a[5:])
data=list(csv.DictReader((root/'reports/p1-real-model-evaluation-round2/results.csv').open(encoding='utf-8-sig')))
for arm in sorted({x['p1'] for x in data}):
 rows=[x for x in data if x['p1']==arm]
 out[arm]={'n':len(rows),**{k:round(sum(float(x[k]) for x in rows),4) for k in ('model_requests','total_seconds','decision_seconds','tool_ms','input_tokens','output_tokens','cache_read_tokens')}}
lock=tomllib.loads((root/'uv.lock').read_text('utf8'))['package']
out['versions']={p['name']:[p['version'],meta.version(p['name'])] for p in lock if p['name'] in ('langchain','langchain-core','langchain-openai','langgraph','langgraph-checkpoint','langgraph-checkpoint-postgres','mcp','openai','a2a-sdk','sqlalchemy','psycopg','fastapi','pydantic','playwright')}
print(out)
Path('audit.json').write_text(json.dumps(out,indent=1),'utf8')