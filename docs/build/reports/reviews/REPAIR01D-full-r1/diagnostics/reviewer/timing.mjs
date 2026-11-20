import {test} from 'node:test';
import assert from 'node:assert/strict';
import {pathToFileURL} from 'node:url';
const url=pathToFileURL(process.env.CLIENT_UNDER_TEST).href;
const {WorkbenchClient,poll}=await import(url);
const wire={items:[],next_cursor:null,snapshot_ref:{schema_uri:'fixture',kind:'fixture',id:'fixture'},completeness:'unknown',omission_codes:[],policy_epoch:'E'};
const tick=()=>new Promise(r=>setImmediate(r));
test('equivalent pending parameter order',async ()=>{
 let done;const gate=new Promise(r=>done=r);let n=0;
 const client=new WorkbenchClient('fixture','masked',async()=>{n++;await gate;return Response.json(wire)});
 const a=client.capabilities({cursor:'record +2',limit:2}),b=client.capabilities({limit:2,cursor:'record +2'});
 const same=a===b;done();await Promise.allSettled([a,b]);client.close();
 assert.equal(same,true,'pending reordered query must share exactly one read');
 assert.equal(n,1);
});
test('new poll retains resource wait across a reordered first bind',async t=>{
 t.mock.timers.enable({apis:['setTimeout','Date'],now:1000});const times=[];
 const client=new WorkbenchClient('fixture','masked',async()=>{times.push(Date.now());return Response.json(wire,{headers:{'Retry-After':'6'}})});
 await client.capabilities({filter_ref:'test',limit:2});const events=[];
 const stop=poll(async req=>{let p=await client.capabilities({limit:2,filter_ref:'test'},req);return {state:p.policy_epoch,terminal:true,retryAfter:0}},x=>events.push(x.state),e=>events.push(e.status),Object.assign(new EventTarget(),{hidden:false}));
 try{
  await tick();t.mock.timers.tick(5999);await tick();assert.deepEqual(times,[1000],'new poll must honor original resource deadline');
  t.mock.timers.tick(1);await tick();assert.deepEqual(times,[1000,7000]);assert.deepEqual(events,['E']);
 }finally{stop();client.close()}
});
console.log('actual module',url);

