import asyncio,json,sys,statistics,time,math
from pathlib import Path
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage, SystemMessage
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatResult, ChatGeneration
from langchain_core.tools import tool
from langchain_core.utils.function_calling import convert_to_openai_tool
from langgraph.checkpoint.memory import InMemorySaver
from agent_workbench.agent.middleware.context_builder import _build_context_block
from agent_workbench.agent.middleware.context_updates import without_context_updates,context_update
from agent_workbench.agent.state import AgentGraphState
from agent_workbench.config.catalog import default_provider_profiles
from agent_workbench.models.context_budget import estimate_value,estimate_request,message_inventory,serialized
from agent_workbench.tools.registry import ToolSelection,build_tools
from datetime import datetime as dt
out={};clock=time.perf_counter_ns
def emit(k,a):
 out[k]=dict(median_ms=round(statistics.median(a),5),p95_ms=round(sorted(a)[math.ceil(len(a)*.95)-1],5),ms=a);print(k,out[k]['median_ms'],out[k]['p95_ms'])
def bench(k,fn,n=60):
 a=[]
 for i in range(n+5):
  start=clock();fn();a.append((clock()-start)/1e6)
 emit(k,a[5:])
@tool
def lookup(code:str)->str:
 """Read a synthetic order."""
 return 'closed'
class Static(BaseChatModel):
 steps:int=0
 @property
 def _llm_type(self):return 'offline'
 def bind_tools(self,tools,**kwargs):return self
 def _generate(self,messages,**kwargs):
  tc=[dict(name='lookup',args={'code':'P01'},id='x')] if self.steps and isinstance(messages[-1],HumanMessage) else []
  return ChatResult(generations=[ChatGeneration(message=AIMessage(content='' if tc else 'OK',tool_calls=tc))])
 async def _agenerate(self,messages,**kwargs):return self._generate(messages)
async def run():
 for cp,steps in [(False,0),(False,1),(True,0),(True,1)]:
  saver=InMemorySaver() if cp else None
  agent=create_agent(Static(steps=steps),tools=[lookup],state_schema=AgentGraphState,checkpointer=saver)
  a=[];read=[]
  for i in range(65):
   conf={'configurable':{'thread_id':str(i)}};t=clock()
   x=await agent.ainvoke({'messages':[HumanMessage(content='Check P01')]},config=conf)
   a.append((clock()-t)/1e6);assert len(x['messages'])==2+2*steps
   if cp:
    t=clock();saved=await saver.aget_tuple(conf);read.append((clock()-t)/1e6);assert saved
  emit(f'graph_mem{int(cp)}_tool{steps}',a[5:])
  if cp:emit(f'get_mem_tool{steps}',read[5:])
asyncio.run(run())
profile=next(iter(default_provider_profiles().values()))
schemas=[convert_to_openai_tool(t) for t in build_tools(ToolSelection(ultra=True))]
out['schema']=dict(count=len(schemas),utf8=len(serialized(schemas).encode()),estimate=estimate_value(schemas))
print(out['schema'])
for n in [10,60,240]:
 state=dict(objective='核对版本变更',plan=[dict(step_id=str(i),status='pending' if i%3 else 'done',description=f'核对归档批次 {i}') for i in range(n)])
 hist=[m for i in range(n) for m in [HumanMessage(content='核对版本'+str(i)),AIMessage(content='已核对归档'+str(i)*40),context_update('host_context_update','旧状态'*200)]]
 def project():return without_context_updates(hist)+[context_update('host_context_update',_build_context_block(state))]
 view=project();assert len(view)==2*n+1
 bench(f'project_{n}',project)
 bench(f'budget_{n}',lambda:estimate_request(view,SystemMessage(content='本地订单'),schemas,profile))
 bench(f'inventory_{n}',lambda:message_inventory(view))
for n in [20,200]:
 saver=InMemorySaver()
 from langgraph.checkpoint.base import empty_checkpoint
 msgs=[HumanMessage(content='核对记录'*100) for _ in range(n)]
 conf={'configurable':{'thread_id':'mem','checkpoint_ns':''}}
 def put():
  cp=empty_checkpoint();cp['channel_values']={'messages':msgs};cp['channel_versions']={'messages':cp['id']}
  saver.put(conf,cp,{'source':'input','step':0},{'messages':cp['id']})
 bench(f'put_{n}',put,30);bench(f'get_{n}',lambda:saver.get_tuple(conf),30)
root=Path(sys.argv[1])/'reports'
rows=[l.split('|') for l in (root/'context-real-model-20261128/acceptance.md').read_text('utf8').splitlines() if l.startswith('| ') and len(l.split('|'))==11 and l.split('|')[1].strip().isdigit()]
assert len(rows)==23,len(rows)
out['attempts']={k:round(sum(float(a[6]) for a in rows if a[2].strip()==k and a[3].strip().isdigit()),3) for k in ['agent','compaction']}
out['attempts']['all_s']=round(sum(float(a[6]) for a in rows),3)
print(out['attempts'])
def delta(a,b):return round((dt.fromisoformat(b)-dt.fromisoformat(a)).total_seconds(),4)
for p in ['architecture-upgrade/live-sleep','architecture-upgrade/live-sleep-fixed','architecture-p1-fixes/live-sleep-fixed']:
 x=json.loads((root/p/'live-results.json').read_text('utf8'))['cases'][0];rs=x['runs'];ws=x['workers']
 def window(z):return delta(min(r['created_at'] for r in z),max(r['updated_at'] for r in z))
 def lengths(z):return [delta(r['created_at'],r['updated_at']) for r in z]
 out[p]=dict(passed=x['passed'],runs=lengths(rs),workers=lengths(ws),worker_window=window(ws),run_window=window(rs),calls=len(x['main_calls']),delivery_s=[[e['kind'],delta(e['created_at'],e['delivered_at']) if e['delivered_at'] else None] for e in x['events']])
 print(p,out[p])
Path('measure.json').write_text(json.dumps(out,ensure_ascii=False,indent=1),'utf8')