import assert from 'node:assert/strict';
import { test } from 'node:test';
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';
const moduleURL = pathToFileURL(realpathSync(process.env.CLIENT_MODULE || 'frontend/src/client.ts')).href;
const {WorkbenchClient, ReadError, poll} = await import(moduleURL);
console.log('Loaded client',moduleURL);
const binding = {stage:'O208',version:'review'};
const reg = {...binding,policy_epoch:'one',items:[]};
const cap = {policy_epoch:'one',items:[],snapshot_ref:{schema_uri:'fixture',kind:'review',id:'one'},completeness:'complete_in_frame',omission_codes:[],next_cursor:null};
const issue = (status,code) => ({type:'urn:enargeia:engine:error',status,code,detail:'fixture',request_id:'review',operation_id:null,retryable:false,next_operation_ids:['next'],field_errors:[{pointer:'/x',code:'field'}]});
const ok = (page,delay) => Response.json(page,{headers:{'Retry-After':String(delay)}});
const limited = () => Response.json(issue(429,'capacity'),{status:429,headers:{'Content-Type':'application/problem+json','Retry-After':'5'}});
const doc = () => Object.assign(new EventTarget(),{hidden:false});
const visible = d => d.dispatchEvent(new Event('visibilitychange'));
const turn = () => new Promise(r=>setImmediate(r));
const clock = t => t.mock.timers.enable({apis:['Date','setTimeout'],now:100});
const projection = (page, wait) => ({state:page.policy_epoch, terminal:false, retryAfter:wait});

for (const capSeconds of [3,37]) {
  test('compound 200 then 429 / capability wait '+capSeconds,async t=>{
    clock(t);
    const calls=[], failures=[], d=doc();
    const c = new WorkbenchClient('fixture','test',async path=>{
      calls.push([String(path), Date.now()]);
      return path==='/workbench/registration'?limited():ok(cap,capSeconds);
    },binding);
    const stop = poll(async req=>{
      const page=await c.capabilities({},req);
      const fromFirst=c.observation('arch_c01_4').retryAfter;
      await c.registration(req);
      return projection(page,Math.max(fromFirst,c.observation('registration').retryAfter));
    }, assert.fail, err=>failures.push([err.status,err.problem?.code,err.retryAfter]),d);
    try {
      await turn();
      assert.deepEqual(failures,[[429,'capacity',5000]]);
      t.mock.timers.tick(5000);
      await turn();
      const physical=calls.filter(([path])=>path.startsWith('/v1/')).map(([,at])=>at);
      console.log('bound path timestamps',capSeconds,calls);
      assert.deepEqual(physical,capSeconds>5?[100]:[100,5100],'compound poll must honor the still-current capability HTTP wait');
    } finally {stop(); c.dispose();}
  });
}

for (const whileProjecting of [false,true]) {
  test('visible during '+(whileProjecting?'pending':'delivered')+' asynchronous projection',async t=>{
    clock(t);
    const d=doc(),calls=[], seen=[], ready=Promise.withResolvers(), barrier=Promise.withResolvers();
    const c=new WorkbenchClient('fixture','test',async()=>{calls.push(Date.now());return ok(reg,31);},binding);
    const stop=poll({source:req=>c.registration(req),project:async page=>{
      const wait=c.observation('registration').retryAfter;
      ready.resolve();
      await barrier.promise;
      return projection(page,wait);
    }},v=>seen.push(v.state),assert.fail,d);
    try {
      await ready.promise;
      if(!whileProjecting){barrier.resolve(); await turn();assert.deepEqual(seen,['one']);}
      visible(d);
      await turn();
      console.log('registration physical GETs at visibility',whileProjecting,calls);
      assert.deepEqual(calls,[100],'already received Retry-After must survive delayed projection');
      barrier.resolve();await turn();
      t.mock.timers.tick(31000);await turn();
      assert.deepEqual(calls,[100,31100]);
    } finally {barrier.resolve();stop();c.dispose();}
  });
}

test('surviving capability deadline after manual registration refresh',async t=>{
  clock(t);
  const d=doc(),calls=[];
  const c=new WorkbenchClient('fixture','test',async path=>{
    if(path==='/workbench/registration')return ok(reg,0);
    calls.push(Date.now());return ok(cap,23);
  },binding);
  await c.registration();
  const stop=poll(async req=>{
    await c.registration(req);
    const page=await c.capabilities({},req);
    return projection(page,c.observation('arch_c01_4').retryAfter);
  },()=>{},assert.fail,d);
  try{
    await turn();
    await c.registration(true);
    visible(d);await turn();
    console.log('capability GETs after manual registration refresh',calls);
    assert.deepEqual(calls,[100],'unrelated manual registration refresh must preserve capability wait');
    t.mock.timers.tick(22999);await turn();assert.deepEqual(calls,[100]);
    t.mock.timers.tick(1);await turn();assert.deepEqual(calls,[100,23100]);
  }finally{stop();c.dispose();}
});

test('two peers consume a delayed diagnostic independently; disposal retires the settled cause',async()=>{
  const attached=Promise.withResolvers(), expected=issue(403,'forbidden'), d=doc();
  let stream, notices=0, calls=0, cancels=0, renewed=false;
  const c=new WorkbenchClient('fixture','test',async()=>{
    calls++; if(renewed)return ok(reg,0);
    return new Response(new ReadableStream({pull(ctrl){stream=ctrl;attached.resolve();},cancel(){cancels++;}},{highWaterMark:0}),{status:403,headers:{'Content-Type':'application/problem+json','Retry-After':'11'}});
  },binding);
  const off=c.onAuthorityChange(()=>{notices++;c.close();});
  const errors=[], stops=[];
  function subscribe() {
    stops.push(poll({source:req=>c.registration(req),project:()=>assert.fail('unexpected success')},assert.fail,err=>{
      assert.ok(err instanceof ReadError);
      errors.push([err.status,err.retryAfter,err.problem?.field_errors[0]?.code]);
      if(err.problem)err.problem.field_errors[0].code='consumed';
    },d));
  }
  try{
    subscribe();subscribe();await attached.promise;
    assert.equal(notices,1);visible(d);await turn();assert.deepEqual(errors,[]);
    stream.enqueue(new TextEncoder().encode(JSON.stringify(expected)));stream.close();await turn();
    subscribe();await turn();assert.deepEqual(errors,Array.from({length:3},()=>[403,11000,'field']));
    assert.equal(calls,1);assert.equal(cancels,0);
    off();c.dispose();subscribe();await turn();assert.deepEqual(errors.at(-1),[401,0,undefined]);
    renewed=true;c.reset('renewed','fresh',binding);assert.deepEqual(await c.registration(),reg);
    assert.equal(calls,2);
  } finally {off();stops.forEach(stop=>stop());c.dispose();}
});

