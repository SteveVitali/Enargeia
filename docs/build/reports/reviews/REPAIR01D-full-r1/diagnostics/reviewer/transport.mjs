import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const mod=pathToFileURL(process.argv[2]).href;
const {WorkbenchClient}=await import(mod);
const mode=process.argv[3];
const binding={stage:'O208',version:'synthetic-v1'};
const good=(epoch)=>Response.json({...binding,policy_epoch:epoch,items:[]});
let sends=0,cancels=0,notices=0,entered;
const notified=new Promise(resolve=>entered=resolve);
let win, body;
const client=new WorkbenchClient('fixture','fixture-csrf',async()=>{
 if(++sends===1) return good('one');
 if(sends>=3) return good('two');
 body=new ReadableStream({cancel(){cancels++}},{highWaterMark:0});
 return new Response(body,{status:503,headers:{'Content-Type':mode==='unused'?'text/plain':'application/problem+json','Retry-After':'23'}});
},binding);
await client.registration();
const off=client.onAuthorityChange(()=>{
 notices++;entered();
 if(mode==='replace'){off();client.reset('another','new-token',binding);win=client.registration();}
});
const first=client.registration(), joined=client.registration();assert.equal(first,joined);
const outcome=Promise.allSettled([first,joined]);await notified;
if(mode==='attached'){for(let i=0;i<8&&!body.locked;i++)await new Promise(r=>setImmediate(r));assert.equal(body.locked,true,'ordinary reader attached');client.dispose();}
if(mode==='unused'){const [a,b]=await outcome;assert.equal(a.reason.status,503);assert.equal(b.reason.retryAfter,23000);}
if(mode==='replace'){assert.equal((await win).policy_epoch,'two');}
if(mode!=='unused')await outcome;
await new Promise(r=>setImmediate(r));
console.log(JSON.stringify({module:mod,mode,cancels,notices,sends,locked:body.locked}));
assert.equal(cancels,1,'physical body cancellation');
assert.equal(body.locked,false,'physical reader released');
assert.equal(notices,1);off();client.close();

