// Build a presentation-only fixture in a fresh temporary directory.
import {pathToFileURL} from 'node:url'
import {resolve} from 'node:path'
import {writeFileSync} from 'node:fs'
const web=resolve(process.argv[2],'web').replaceAll('\\','/')
const {build}=await import(pathToFileURL(web+'/node_modules/vite/dist/node/index.js'))
writeFileSync('archive.tsx',`
import {createRoot} from 'react-dom/client'
import {api} from '${web}/src/api/client.ts'
import {TaskResults} from '${web}/src/pages/TaskResults.tsx'
import '${web}/src/style.css'
import '${web}/src/console.css'
import '${web}/src/shell/shell.css'
import '${web}/src/pages/task-workspace.css'
import '${web}/src/pages/results.css'
const root=createRoot(document.querySelector('#root'))
const records=Array.from({length:101},(_,i)=>({id:'r'+i,title:'归档记录 '+(i+1),status:'candidate',verification_id:null,revision:1,evidence_refs:[]}))
records[0]={...records[0],title:'会议纪要 · 修订版',description:'12 月 19 日的交付日期已核对。',status:'confirmed',verification_id:'v2'}
records[100]={...records[100],title:'历史交付日期',status:'confirmed',verification_id:'v1'}
const reports=[3,2,1].map(version=>({version,created_at:'2026-12-'+(10+version)+'T06:00:00Z',status:'completed',is_historical:version!==3}))
window.calls={pages:[],details:0}
Object.assign(api,{
 attachments:async()=>({attachments:[]}),reports:async()=>({reports}),workerFindings:async()=>[],
 report:async()=>{window.calls.details++;return {...reports[0],artifact_refs:[]}},
 findings:async(_,at=0)=>{window.calls.pages.push(at);return {findings:records.slice(at,at+100),next_offset:at+100<records.length?at+100:null}}
})
function show(){root.render(<TaskResults sessionId="s" missionId="m" cards={[]} findings={[...records]} />)}
window.change=()=>{
 records[100]={...records[100],status:'candidate',verification_id:null,revision:2}
 records.unshift({id:'new',title:'新增档案 · 交付确认单',description:'仍在等待双方签字。',status:'candidate',verification_id:null,revision:1})
 show()
}
show()
`)
await build({configFile:false,root:process.cwd(),cacheDir:resolve('cache'),resolve:{alias:{'react-dom':web+'/node_modules/react-dom',react:web+'/node_modules/react'}},build:{outDir:'bundle',lib:{entry:resolve('archive.tsx'),name:'ArchiveFixture',formats:['iife'],fileName:()=> 'archive.js',cssFileName:'archive'}},define:{'process.env.NODE_ENV':'"production"'}})
