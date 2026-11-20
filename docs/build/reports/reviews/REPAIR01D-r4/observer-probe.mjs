import assert from 'node:assert/strict';
import {test} from 'node:test';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
const sourceURL = pathToFileURL(resolve(process.env.REVIEW_MODULE));
const { WorkbenchClient, poll, ReadError } = await import(sourceURL);
console.log('module', sourceURL.href);
const settle = () => new Promise(r => setImmediate(r));
const visibility = () => Object.assign(new EventTarget(), {hidden:false});
const binding = {stage:'O208',version:'fixture'};
const page = epoch => ({...binding, policy_epoch:epoch,items:[]});
const ok = epoch => Response.json(page(epoch));
const problem = (status, code) => ({
  type:'urn:enargeia:engine:error',status,code,detail:'Fixture busy',request_id:'sample',operation_id:null,
  retryable:false,next_operation_ids:[],field_errors:[{pointer:'/example',code:'sample'}]
});
const refused = (status,code) => new Response(JSON.stringify(problem(status,code)),{
  status,headers:{'Content-Type':'application/problem+json','Retry-After':'67'}
});
const projection = p => ({state:p.policy_epoch,terminal:true,retryAfter:0});
for (const variant of ['exact source','function projection','wrapped source']) {
  test('current successful delivery after manual refresh / '+variant,async()=>{
    let calls=0;
    const c=new WorkbenchClient('local','fixture',async()=>ok(String(++calls)),binding);
    const checkpoint=Promise.withResolvers(), resume=Promise.withResolvers();
    const delayed = async p => { checkpoint.resolve(); await resume.promise; return p; };
    const form = variant==='exact source'
      ? {source: f=>c.registration(f),project:async p=>projection(await delayed(p))}
      : variant==='function projection'
      ? async f=>projection(await delayed(await c.registration(f)))
      : {source: async f=>({page:await c.registration(f)}), project:async wrapper=>projection(await delayed(wrapper.page))};
    const results=[];
    const stop=poll(form, v=>results.push(v.state),e=>results.push(e.status),visibility());
    try {
      await checkpoint.promise;
      assert.equal((await c.registration(true)).policy_epoch,'2');
      resume.resolve();
      await settle();
      console.log(variant,{results,calls});
      assert.deepEqual(results,[409]);
    } finally {stop(); c.dispose();}
  });
}
test('nonterminal rejection delivery follows the same manual refresh as a page',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1});
  let calls=0, refetched;
  const c=new WorkbenchClient('local','fixture',async()=>++calls===1?refused(429,'capacity'):ok('fresh'),binding);
  const events=[[],[]];
  const stops=events.map((ev,i)=>poll({source:f=>c.registration(f),project:projection},
    v=>ev.push(v.state), e=>{
      ev.push(e.status);
      if (i===0 && e.status===429) refetched=c.registration(true);
    },visibility()));
  try {
    await settle(); assert.equal((await refetched).policy_epoch,'fresh');
    t.mock.timers.tick(2000); await settle();
    console.log('same-session refresh after refusal',{events,calls});
    assert.deepEqual(events,[[429,'fresh'],[409,'fresh']]);
  } finally {stops.forEach(stop=>stop()); c.dispose();}
});
test('one consumer sorting a list leaves peer order intact',async()=>{
  const wire={items:[],next_cursor:null,snapshot_ref:{schema_uri:'local',kind:'test',id:'one'},completeness:'partial',
    omission_codes:['z','a'],policy_epoch:'one'};
  let calls=0;
  const c=new WorkbenchClient('local','fixture',async()=>{calls++;return Response.json(wire);});
  try {
    const a=c.capabilities(), b=c.capabilities(); assert.equal(a,b);
    const copy=(await a).omission_codes.toSorted();
    assert.deepEqual(copy,['a','z']); assert.deepEqual((await b).omission_codes,['z','a']);
    try {(await a).omission_codes.sort();} catch(e){assert.ok(e instanceof TypeError);}
    console.log('peer order',(await b).omission_codes,'fetches',calls);
    assert.deepEqual((await b).omission_codes,['z','a']);
  } finally {c.dispose();}
});
test('consuming a diagnostic field leaves subsequent readers intact',async()=>{
  const c=new WorkbenchClient('local','fixture',async()=>refused(503,'dependency_unavailable'),binding);
  try {
    const a=c.registration(), b=c.registration();
    const result=await a.catch(e=>e);
    assert.ok(result instanceof ReadError); assert.equal(result.retryAfter,67000);
    result.problem.field_errors.pop();
    assert.deepEqual((await b.catch(e=>e)).problem.field_errors,[{pointer:'/example',code:'sample'}]);
  } finally {c.dispose();}
});
test('observing a scheduling result cannot change the producer deadline',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1});
  let calls=0;
  const stop=poll(async()=>({state:String(++calls),terminal:false,retryAfter:67000}),
    v=>{v.retryAfter=0;},assert.fail,visibility());
  try {
    await settle(); t.mock.timers.tick(2000); await settle();
    console.log('scheduled reads before original deadline',calls);
    assert.equal(calls,1);
  } finally {stop();}
});
test('visibility from callback respects just-observed backoff',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1});
  const visible=visibility(); let calls=0;
  const stop=poll(async()=>({state:String(++calls),terminal:false,retryAfter:67000}),
    ()=>{if(calls===1)visible.dispatchEvent(new Event('visibilitychange'));},assert.fail,visible);
  try {
    await settle(); console.log('requests at t=1 before Retry-After',calls);
    assert.equal(calls,1);
  } finally {stop();}
});
for(const [status,code] of [[401,'unauthenticated'],[403,'forbidden'],[404,'absent'],[503,'dependency_unavailable']]){
  test('pending and settled Problem is owned at HTTP '+status,async()=>{
    const attached=Promise.withResolvers(); let stream, token='fixture', notices=0, calls=0, cancels=0;
    const c=new WorkbenchClient('local',token,async()=>{
      calls++;
      if(token==='renewed') return ok('current');
      return new Response(new ReadableStream({pull(controller){stream=controller;attached.resolve();},cancel(){cancels++;}},{highWaterMark:0}),
        {status,headers:{'Content-Type':'application/problem+json','Retry-After':'67'}});
    },binding);
    const d=visibility(); const failures=[]; const stops=[];
    const start=()=>poll({source:f=>c.registration(f),project:projection},
      ()=>assert.fail('expected refusal'),e=>failures.push([e.status,e.retryAfter,e.problem]),d);
    const unbind=c.onAuthorityChange(()=>{notices++;c.close();});
    try {
      stops.push(start()); await attached.promise; stops.push(start());
      d.dispatchEvent(new Event('visibilitychange'));
      assert.equal((await c.registration(true).catch(e=>e)).status,401);
      assert.equal(failures.length,0); assert.equal(notices,1); assert.equal(calls,1);
      stream.enqueue(new TextEncoder().encode(JSON.stringify(problem(status,code))));stream.close();
      await settle(); stops.push(start()); await settle();
      assert.deepEqual(failures,Array.from({length:3},()=>[status,67000,problem(status,code)]));
      assert.equal(cancels,0); assert.equal(calls,1);
      unbind(); c.dispose(); token='renewed'; c.reset('local',token,binding);
      assert.equal((await c.registration(true)).policy_epoch,'current'); assert.equal(calls,2);
    } finally {stops.forEach(stop=>stop()); unbind(); c.dispose();}
  });
}
test('a delayed ordinary failure cannot replace a newer completed 200',async()=>{
  let calls=0;
  const c=new WorkbenchClient('local','fixture',async()=>++calls===1?refused(429,'capacity'):ok('new'),binding);
  const checkpoint=Promise.withResolvers(),release=Promise.withResolvers(),events=[];
  const stop=poll({source:async f=>{
    try{return await c.registration(f);} catch(e){checkpoint.resolve();await release.promise;throw e;}
  },project:projection},v=>events.push(v.state),e=>events.push([e.status,e.retryAfter]),visibility());
  try {
    await checkpoint.promise;
    assert.equal((await c.registration(true)).policy_epoch,'new');
    assert.equal(c.observation('registration').status,200); release.resolve(); await settle();
    console.log('after newer 200, callback received',events);
    assert.deepEqual(events,[[409,0]]);
  } finally {stop(); c.dispose();}
});
test('ordinary success, with passive observer, waits for the full deadline',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1}); let calls=0;
  const visible=visibility(); const stop=poll(async()=>({state:String(++calls),terminal:false,retryAfter:67000}),
    ()=>{},assert.fail,visible);
  try {
    await settle(); visible.dispatchEvent(new Event('visibilitychange')); t.mock.timers.tick(66999);
    await settle(); assert.equal(calls,1);
    t.mock.timers.tick(1); await settle(); assert.equal(calls,2);
  } finally {stop();}
});
test('transport failure from prior request stays retired on replacement',async()=>{
  let calls=0;
  const c=new WorkbenchClient('local','fixture',async()=>{
    if(++calls===1)throw new TypeError('fixture offline'); return ok('replacement');
  },binding);
  const checkpoint=Promise.withResolvers(),release=Promise.withResolvers(),events=[];
  const stop=poll({source:async f=>{
    try{return await c.registration(f);} catch(e){checkpoint.resolve();await release.promise;throw e;}
  },project:projection},v=>events.push(v.state),e=>events.push(e instanceof ReadError?e.status:e.message),visibility());
  try {
    await checkpoint.promise; c.reset('replacement','local',binding);
    assert.equal((await c.registration()).policy_epoch,'replacement');
    release.resolve(); await settle(); console.log('after successful replacement',events);
    assert.deepEqual(events,[409]);
  } finally {stop(); c.dispose();}
});
test('supplying a previously unavailable binding from failure callback keeps polling',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1});
  let calls=0, next;
  const c=new WorkbenchClient('local','fixture',async()=>{calls++;return ok('bound');});
  const events=[];
  const stop=poll({source:f=>c.registration(f),project:projection},v=>events.push(v.state),e=>{
    events.push(e.status); c.reset('local','renewed',binding); next=c.registration();
  },visibility());
  try {
    await settle(); assert.equal((await next).policy_epoch,'bound'); t.mock.timers.tick(2000); await settle();
    console.log('binding supplied in callback',{events,calls});
    assert.deepEqual(events,[503,'bound']);
  } finally {stop(); c.dispose();}
});
