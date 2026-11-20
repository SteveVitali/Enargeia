import assert from 'node:assert/strict';
import {test} from 'node:test';
import {pathToFileURL} from 'node:url';
const url=pathToFileURL(process.env.REVIEW_CLIENT);
const {WorkbenchClient,ReadError,poll}=await import(url);
console.info('subject',url.href);
const binding={stage:'O208',version:'test-catalog'};
const page={...binding,policy_epoch:'current',items:[]};
const doc=()=>Object.assign(new EventTarget(),{hidden:false});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function watcher(client, visibility){
  const settled=Promise.withResolvers();
  const stop=poll(async fresh=>{
    const p=await client.registration(fresh);
    return {state:p.policy_epoch,retryAfter:0,terminal:true};
  },v=>settled.resolve({seen:v.state}),e=>settled.resolve(facts(e)),visibility);
  return {stop,result:settled.promise};
}
function facts(e){
  assert.ok(e instanceof ReadError);
  return {status:e.status,problem:e.problem,retryAfter:e.retryAfter};
}
function setup(status,code){
  const prob={type:'urn:enargeia:engine:error',status,code,detail:'Local fixture diagnostic',request_id:'recheck-request',operation_id:null,retryable:false,next_operation_ids:[],field_errors:[]};
  const attached=Promise.withResolvers();
  let stream,cancels=0,calls=0;
  const client=new WorkbenchClient('scope','token',async (_url,init)=>{
    calls++;
    if(new Headers(init.headers).get('X-CSRF-Token')==='renewed') return Response.json(page);
    return new Response(new ReadableStream({
      pull(controller){stream=controller; attached.resolve();},
      cancel(){cancels++;}
    },{highWaterMark:0}),{status,headers:{'Content-Type':'application/problem+json','Retry-After':'23'}});
  },binding);
  return {client,prob,attached:attached.promise,finish(){
    stream.enqueue(new TextEncoder().encode(JSON.stringify(prob)));stream.close();
  },counts:()=>[calls,cancels]};
}
for(const [status,code] of [[403,'forbidden'],[404,'absent'],[503,'dependency_unavailable'],[401,'unauthenticated']]){
 test('same terminal diagnostic at notification, visible refresh and later poll '+status,{timeout:2000},async()=>{
   const f=setup(status,code),c=f.client,d=doc();
   let listener,notices=0;
   const unbind=c.onAuthorityChange(()=>{notices++;c.close();listener=watcher(c,d);});
   try{
     const owner=c.registration().then(()=>assert.fail('expected refusal'),facts);
     await f.attached;
     d.dispatchEvent(new Event('visibilitychange'));
     d.dispatchEvent(new Event('visibilitychange'));
     const manual=await c.registration(true).catch(facts);
     assert.deepEqual(manual,{status:401,problem:undefined,retryAfter:0});
     assert.deepEqual(f.counts(),[1,0]);
     f.finish();
     const expected={status,problem:f.prob,retryAfter:23000};
     assert.deepEqual(await owner,expected);
     assert.deepEqual(await listener.result,expected,'pending poll should receive the actual HTTP diagnostic');
     assert.deepEqual(await watcher(c,d).result,expected,'settled poll should receive the same HTTP diagnostic');
     assert.equal(notices,1);
     unbind();
     c.reset('new scope','renewed',binding);
     assert.deepEqual(await watcher(c,d).result,{seen:'current'});
     assert.deepEqual(f.counts(),[2,0]);
   }finally{unbind();listener?.stop();c.dispose();}
 });
}
for(const action of ['dispose','replace']){
 test('queued diagnostic observer sees actual lifetime transition '+action,{timeout:2000},async()=>{
   const f=setup(503,'current_authority_unknown'),c=f.client,d=doc();
   try {
     const winner=c.registration().catch(facts);
     await f.attached;
     const observer=watcher(c,d);
     await tick();
     if(action==='dispose') c.dispose();
     else c.reset('replacement','renewed',binding);
     const local={status:401,problem:undefined,retryAfter:0};
     assert.deepEqual(await winner,local);
     assert.deepEqual(await observer.result,local);
     assert.deepEqual(f.counts(),[1,1]);
     if(action==='replace') assert.deepEqual(await c.registration(true),page);
   }finally{c.dispose();}
 });
}
test('first poll consumer keeps its valid observed state after a reentrant fresh read',{timeout:2000},async()=>{
 const f=setup(503,'dependency_unavailable'),c=f.client,d=doc(),seen=[];
 let stop;
 try{
   stop=poll(async fresh=>({state:(await c.registration(fresh)).policy_epoch,terminal:true,retryAfter:0}),
     v=>seen.push(v.state),e=>{seen.push(e.status);c.reset('updated','renewed',binding);d.dispatchEvent(new Event('visibilitychange'));},d);
   await f.attached;f.finish();await tick();
   assert.deepEqual(seen,[503,'current']);assert.deepEqual(f.counts(),[2,0]);
 }finally{stop?.();c.dispose();}
});
