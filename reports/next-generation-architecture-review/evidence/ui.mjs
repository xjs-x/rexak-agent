import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import {writeFileSync} from 'node:fs'
const base=resolve(process.argv[2],'web').replaceAll('\\','/')
const {build}=await import(pathToFileURL(base+'/node_modules/vite/dist/node/index.js'))
writeFileSync('sample.tsx',`
import { createRoot } from 'react-dom/client'
import { flushSync } from 'react-dom'
import { TaskTeam } from '${base}/src/pages/TaskWorkspace.tsx'
import { api } from '${base}/src/api/client.ts'
import { workCards } from '${base}/src/pages/taskPresentation.ts'
import { useTaskTeam } from '${base}/src/pages/taskReads.ts'
import '${base}/src/style.css'
import '${base}/src/console.css'
import '${base}/src/shell/shell.css'
import '${base}/src/pages/task-workspace.css'
Object.assign(api,{attachments:async()=>({attachments:[]}),reports:async()=>({reports:[]}),findings:async()=>({findings:[]}),workerFindings:async()=>[]})
const root=createRoot(document.querySelector('#root'))
const make=(n,p)=>Array.from({length:n},(_,i)=>({id:p+i,state:'completed',attempts:[],objective:'文件归档 '+i,created_at:new Date(i).toISOString(),updated_at:new Date(i).toISOString()}))
const snapshot={session:{id:'s'},mission:{id:'m',status:'active',objective:'复核归档'}}
window.sample=(n)=>{
 const items=make(n,'w'),a=[]
 for(let i=0;i<13;i++){
  const t=performance.now()
  const cards=workCards(items,[],'m')
  flushSync(()=>root.render(<TaskTeam key={n} snapshot={snapshot} cards={cards} total={n} />))
  void document.body.offsetHeight
  a.push(performance.now()-t)
 }
 return {first:a[0],update:a.slice(2),cards:document.querySelectorAll('.task-work-card').length,nodes:document.querySelectorAll('*').length}
}
const work=make(500,'w'),direct=make(500,'d')
const counts={work:0,direct:0}
function read(items,key,name,cursor,limit){
 counts[name]++
 const i=Number(cursor||0)
 return {active_work_items:[],active_tasks:[],[key]:items.slice(i,i+limit),total:items.length,loaded:limit,has_more:i+limit<items.length,next_before:i+limit<items.length?String(i+limit):null}
}
Object.assign(api,{taskWorkItems:async(_,n,c)=>read(work,'work_items','work',c,n),delegations:async(_,c,n)=>read(direct,'tasks','direct',c,n)})
function Test(){
 const state=useTaskTeam('s','m',true)
 window.test=state
 return null
}
import { TaskResults } from '${base}/src/pages/TaskResults.tsx'
const records=Array.from({length:101},(_,i)=>({id:'r'+i,title:'档案'+i,status:'candidate',verification_id:null,evidence_refs:[]}))
records[100]={...records[100],status:'confirmed',verification_id:'v1'}
window.showResults=()=>{
 api.findings=async(_,at=0)=>({findings:records.slice(at,at+100),next_offset:at?null:100})
 root.render(<TaskResults sessionId="s" missionId="m" cards={[]} findings={[]} />)
}
window.change=()=>{
 records[100]={...records[100],status:'candidate',verification_id:null}
 records.unshift({...records[0],id:'new',title:'新增档案'})
}
window.counts=counts
window.start=()=>root.render(<Test/>)
`)
await build({configFile:false,root:process.cwd(),cacheDir:resolve('cache'),resolve:{alias:{'react-dom':base+'/node_modules/react-dom',react:base+'/node_modules/react'}},build:{outDir:'bundle',lib:{entry:resolve('sample.tsx'),name:'Fixture',formats:['iife'],fileName:()=> 'sample.js',cssFileName:'sample'}},define:{'process.env.NODE_ENV':'"production"'}})