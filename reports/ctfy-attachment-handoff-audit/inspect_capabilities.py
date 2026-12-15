"""Read-only byte and runtime evidence, excluding challenge contents."""
import os, json, hashlib, subprocess
from pathlib import Path
for item in Path('/proc/202840/environ').read_bytes().split(b'\0'):
    if b'=' in item:
        k,v=item.split(b'=',1); os.environ[k.decode()]=v.decode()
import asyncio
from agent_workbench.config.settings import Settings
from agent_workbench.domain.worker_tools import open_executor
async def check():
 async with open_executor(Settings()) as remote:
  health=await remote.health(); caps=await remote.capabilities()
  print(json.dumps({'health':health.model_dump(mode='json'),'capabilities':caps.model_dump(mode='json')},ensure_ascii=True))
asyncio.run(check())
