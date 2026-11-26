import assert from 'node:assert/strict';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';
const moduleURL=pathToFileURL(process.env.CHECK_CLIENT).href;
const {WorkbenchClient,poll,ReadError}=await import(moduleURL);
console.log("module", moduleURL);
const tick=()=>new Promise(r=>setImmediate(r));
const latch=()=>Promise.withResolvers();
const doc=()=>Object.assign(new EventTarget(),{hidden:false});
const visible=d=>d.dispatchEvent(new Event("visibilitychange"));
const binding={version:"fixture",stage:"O208"};
const reg=()=>Response.json({...binding,items:[],policy_epoch:"e"});
const page=(id,delay=0)=>Response.json({items:[],next_cursor:String(id),snapshot_ref:{schema_uri:"fixture",kind:"item",id:"example"},completeness:"complete_in_frame",omission_codes:["A"],policy_epoch:"e"},{headers:{"Retry-After":String(delay)}});
const a={cursor:"é +&/%",filter_ref:"02",limit:6}, b={limit:6,filter_ref:"02",cursor:"é +&/%"};
const convert=p=>({state:p.next_cursor,terminal:true,retryAfter:0});
test("query identity preserves exact wire URL, page ownership and distinct read",async()=>{
  const paths=[], held=latch();
  const c=new WorkbenchClient("S","T",async u=>{
    const id=paths.push(u);
    if(id>1) await held.promise;
    return page(id);
  });
  try{
    await c.capabilities();
    const fan=[c.capabilities(a),c.capabilities(b),c.capabilities({...b,filter_ref:"2"})];
    held.resolve();
    const pages=await Promise.all(fan);
    assert.equal(fan[0]===fan[1],true,"equivalent in-flight GET returned different promises");
    assert.deepEqual(pages.map(p=>p.next_cursor),["2","2","3"]);
    assert.equal(paths[1],"/v1/engine/capabilities?cursor=%C3%A9+%2B%26%2F%25&filter_ref=02&limit=6");
    assert.equal(Object.isFrozen(pages[0].omission_codes),true);
    assert.deepEqual(pages[1].omission_codes,["A"]);
  }finally{held.resolve();c.dispose()}
});
for (const [order, query] of [["matching",a],["reordered",b]]) test("a direct GET that finishes early can renew the wait without delivering its page to a poll: "+order,async t=>{
  t.mock.timers.enable({apis:["Date","setTimeout"],now:100000});
  const d=doc(), calls=[], seen=[], faults=[];
  const held=latch();
  const c=new WorkbenchClient("S","T",async()=>{
    const id=calls.push(Date.now());
    if(id===2)await held.promise;
    return page(id,id===1?8:id===2?11:0);
  });
  let stop;
  try{
    await c.capabilities(a);
    stop=poll({source:req=>c.capabilities(query,req),project:convert},(p,at)=>seen.push([p.state,at]),e=>faults.push(e),d);
    visible(d);
    t.mock.timers.tick(1000);
    const direct=c.capabilities(a);
    await tick();
    held.resolve();
    assert.equal((await direct).next_cursor,"2");
    await tick();
    assert.deepEqual(seen,[],"an early direct body crossed the poll's original deadline");
    t.mock.timers.tick(7000);await tick();
    assert.deepEqual(calls,[100000,101000],"renewed resource deadline was lost");
    assert.deepEqual(seen,[]);
    t.mock.timers.tick(3999);await tick();
    assert.deepEqual(seen,[]);
    t.mock.timers.tick(1);await tick();
    assert.deepEqual(calls,[100000,101000,112000]);
    assert.deepEqual(seen,[["3",112000]]);
    assert.deepEqual(faults,[]);
  }finally{held.resolve();stop?.();c.dispose()}
});
test("two deadlines preserve the still-pending direct body for the eligible poll",async t=>{
  t.mock.timers.enable({apis:["Date","setTimeout"],now:200000});
  const d=doc(), calls=[], seen=[];const held=latch();
  const c=new WorkbenchClient("S","T",async()=>{
    const id=calls.push(Date.now());if(id===2)await held.promise;return page(id,id===1?8:31);
  });
  let off;
  try{
    await c.capabilities(a);
    off=poll({source:r=>c.capabilities(b,r),project:convert},(v,at)=>seen.push([v.state,at]),assert.fail,d);
    visible(d);
    t.mock.timers.tick(1000);const direct=c.capabilities(a);
    t.mock.timers.tick(6999);await tick();assert.deepEqual(seen,[]);
    t.mock.timers.tick(1);await tick();assert.deepEqual(calls,[200000,201000],"pending equivalent GET should satisfy eligible subscriber");
    held.resolve();await direct;await tick();
    assert.deepEqual(seen,[["2",208000]]);
    assert.equal(c.observation("arch_c01_4").retryAfter,31000);
  }finally{held.resolve();off?.();c.dispose()}
});
test("two polls share pending and settled refusal then accept an ordinary replacement",async()=>{
  const body={type:"urn:enargeia:engine:error",status:503,code:"dependency_unavailable",detail:"Temporarily unavailable",request_id:"probe",operation_id:null,retryable:false,next_operation_ids:["read"],field_errors:[{pointer:"/x",code:"wait"}]};
  const d=doc(), attached=latch(), notices=[], outcomes=[], stops=[];let stream, calls=0,cancel=0,live=false;
  const c=new WorkbenchClient("S","T",async p=>{
    calls++;
    if(live||p!=="/workbench/registration") return p==="/workbench/registration"?reg():page("seed");
    return new Response(new ReadableStream({pull(ctrl){stream=ctrl;attached.resolve()},cancel(){cancel++}},{highWaterMark:0}),{status:503,headers:{"Content-Type":"application/problem+json","Retry-After":"17"}});
  },binding);
  const watch=()=>poll({source:req=>c.registration(req),project:()=>({state:"unreachable",terminal:true,retryAfter:0})},assert.fail,e=>{
    assert.ok(e instanceof ReadError);
    const problem=e.problem;
    outcomes.push([e.status,e.retryAfter,problem.field_errors[0].code]);
    problem.field_errors[0].code="observer edit";
  },d);
  const off=c.onAuthorityChange(()=>{notices.push(c.observation("arch_c01_4"));c.close()});
  try{
    await c.capabilities();
    stops.push(watch(),watch());await attached.promise;
    assert.deepEqual(notices,[undefined]);visible(d);await tick();assert.deepEqual(outcomes,[]);
    stream.enqueue(new TextEncoder().encode(JSON.stringify(body)));stream.close();await tick();
    stops.push(watch());await tick();
    assert.deepEqual(outcomes,Array(3).fill([503,17000,"wait"]));assert.equal(calls,2);assert.equal(cancel,0);
    off();live=true;c.reset("new","new-token",binding);assert.equal((await c.registration(true)).policy_epoch,"e");assert.equal(calls,3);
  }finally{off();for(const stop of stops)stop();c.dispose()}
});
test("a staggered visible peer receives the same 429 during its renewed wait",async t=>{
  t.mock.timers.enable({apis:["Date","setTimeout"],now:700000});
  const d=doc(), bind=latch(), release=latch(), started=[], errors=[[],[]], stops=[];
  const typed={type:"urn:enargeia:engine:error",status:429,code:"capacity",detail:"Fixture wait",request_id:"r",operation_id:null,retryable:true,next_operation_ids:[],field_errors:[]};
  const c=new WorkbenchClient("S","T",async()=>{
    started.push(Date.now()); if(started.length===1)return page(1,5);
    return Response.json(typed,{status:429,headers:{"Content-Type":"application/problem+json","Retry-After":"13"}});
  });
  try{
    await c.capabilities(a);
    for(let i=0;i<2;i++)stops.push(poll(async req=>{
      if(req.fresh && i)await bind.promise;
      try{return convert(await c.capabilities(i?b:a,req))}
      catch(e){if(!i)await release.promise;throw e}
    },assert.fail,e=>{errors[i].push([e.status,e.retryAfter,e.problem?.code])},d));
    visible(d);t.mock.timers.tick(5000);await tick();
    assert.deepEqual(started,[700000,705000]);
    bind.resolve();await tick();
    const expected=[429,13000,"capacity"];
    assert.deepEqual(errors[1],[expected],"staggered peer missed the held 429 from its shared visibility event");
    assert.deepEqual(errors[0],[]);release.resolve();await tick();
    assert.deepEqual(errors[0],[expected]);assert.deepEqual(started,[700000,705000]);
  }finally{bind.resolve();release.resolve();stops.forEach(fn=>fn());c.dispose()}
});
