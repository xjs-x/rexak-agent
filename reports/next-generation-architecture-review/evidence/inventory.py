import sys, ast, json, hashlib, pathlib, collections, subprocess, re
root=pathlib.Path(sys.argv[1])
def digest(b):return hashlib.sha256(b).hexdigest()
rows={}; tables={}; counts=collections.Counter()
for folder in ['src','worker/src','web/src','executor/src','migrations/versions','tests','executor/tests','worker/test','scripts','deploy']:
 for f in sorted((root/folder).rglob('*')):
  if f.suffix not in ('.py','.tsx','.ts','.css','.sql','.ps1','.cmd','.sh','.js','.mjs') or not f.is_file():continue
  b=f.read_bytes(); s=b.decode('utf-8'); name=f.relative_to(root).as_posix();counts[folder]+=1
  row=rows[name]=dict(sha256=digest(b),lines=len(s.splitlines()))
  if f.suffix=='.py':
   tree=ast.parse(s.lstrip('\ufeff')); row['definitions']={n.name:n.lineno for n in tree.body if hasattr(n,'name')}
   if name.endswith('persistence/tables.py'):
    for n in tree.body:
     if not isinstance(n,ast.ClassDef):continue
     t=next((m.value.value for m in n.body if isinstance(m,ast.Assign) and getattr(m.targets[0],'id','')=='__tablename__'),None)
     if t:tables[t]=dict(line=n.lineno,fields=[m.target.id for m in n.body if isinstance(m,ast.AnnAssign)],constraints=[ast.unparse(m) for m in ast.walk(n) if isinstance(m,ast.Call) and getattr(m.func,'id','') in ['Index','UniqueConstraint','PrimaryKeyConstraint']])
  elif f.suffix in ('.tsx','.ts'):row['symbols']={m[1]:s.count('\n',0,m.start())+1 for m in re.finditer(r'^(?:export )?(?:async )?(?:function|class|interface|type) (\w+)',s,re.M)}
for name in ['AGENTS.md','docs/implementation-status.md','pyproject.toml','uv.lock','web/package.json','worker/package.json','worker/package-lock.json','web/pnpm-lock.yaml','web/openapi.json','compose.yaml','start-workbench.cmd']:
 if (root/name).exists(): rows[name]=dict(sha256=digest((root/name).read_bytes()))
print(counts,len(rows),len(tables));print(' '.join(tables))
status=subprocess.check_output(['git','status','--porcelain','-z'],cwd=root).split(b'\x00')
status=[s for s in status if s and b'reports/next-generation-architecture-review' not in s]
out=dict(files=rows,counts=dict(counts),tables=tables,git_entries=len(status),status_hash=digest(b'\0'.join(status)))
pathlib.Path(sys.argv[2]).write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf8')