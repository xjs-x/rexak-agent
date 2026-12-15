import {createRequire} from 'node:module'
import {pathToFileURL} from 'node:url'
import {writeFileSync} from 'node:fs'
import {resolve} from 'node:path'
const path=resolve(process.argv[2],'worker'),req=createRequire(path+'/package.json')
await import(pathToFileURL(req.resolve('tsx')))
const {createPiWorker}=await import(pathToFileURL(path+'/src/pi-runtime.ts'))
const out={}
async function sample(name,fn){
 const ms=[]
 for(let i=0;i<35;i++){
  const t=performance.now();await fn();if(i>=5)ms.push(performance.now()-t)
 }
 const a=[...ms].sort((a,b)=>a-b)
 out[name]={ms,median:(a[14]+a[15])/2,p95:a[28]}
 console.log(name,out[name].median,out[name].p95)
}
const fresh=()=>createPiWorker('核对订单版本')
async function once(){const w=fresh();await w.run();if(w.observations.length!==2||w.usage().calls!==3)throw Error('fixture')}
await sample('construct',fresh)
await sample('one',once)
await sample('serial4',async()=>{for(let i=0;i<4;i++)await once()})
await sample('all4',()=>Promise.all(Array.from({length:4},once)))
writeFileSync('pi.json',JSON.stringify(out,null,1))