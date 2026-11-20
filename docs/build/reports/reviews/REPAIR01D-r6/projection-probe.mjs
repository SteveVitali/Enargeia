import assert from "node:assert/strict";
import {test} from "node:test";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const url=pathToFileURL(resolve("frontend/src/client.ts"));
const {WorkbenchClient,poll}=await import(url);
console.log("Product module",url.href);
const binding={stage:"O208",version:"fixture"};
const page={...binding,items:[],policy_epoch:"1"};
const caps={policy_epoch:"1",items:[],next_cursor:null,omission_codes:[],completeness:"complete_in_frame",snapshot_ref:{schema_uri:"test",kind:"fixture",id:"1"}};
const doc=()=>Object.assign(new EventTarget(),{hidden:false});
const turn=()=>new Promise(ok=>setImmediate(ok));

for(const memoized of [false,true]) {
  test("delivery of a "+(memoized?"memoized":"fresh")+" projection to two consumers",async t=>{
    t.mock.timers.enable({apis:["setTimeout","Date"],now:100});
    let gets=0;
    const c=new WorkbenchClient("scope","token",async()=>{gets++;return Response.json(page);},binding);
    const d=doc(), memo=new WeakMap(), reports=[[],[]];
    const projection={
      source:req=>c.registration(req),
      project:p=>{
        if(memoized && memo.has(p)) return memo.get(p);
        const result={state:p.policy_epoch,terminal:false,retryAfter:19000,labels:["ready"]};
        memo.set(p,result);return result;
      }
    };
    const stops=reports.map((reports,i)=>poll(projection,value=>{
      reports.push([value.state,value.retryAfter,[...value.labels]]);
      if(i===0) {value.labels.pop();value.retryAfter=0;}
    },assert.fail,d));
    try {
      await turn();assert.equal(gets,1);
      console.log("delivered",JSON.stringify(reports));
      t.mock.timers.tick(2000); await turn();
      console.log("GET count at 2 seconds",gets);
      assert.deepEqual(reports[1][0],["1",19000,["ready"]],"independent observations from the same successful read");
      assert.equal(gets,1,"no periodic GET before the projected wait");
    } finally {stops.forEach(stop=>stop());c.dispose();}
  });
}

for(const readPeer of [false,true]) {
  test("registration Retry-After with a successful same-epoch peer="+readPeer,async t=>{
    t.mock.timers.enable({apis:["setTimeout","Date"],now:100});
    const d=doc(), times=[],out=[];
    const limited={type:"urn:enargeia:engine:error",status:429,code:"capacity",request_id:"wait",detail:"Wait",operation_id:null,retryable:true,next_operation_ids:[],field_errors:[]};
    const c=new WorkbenchClient("scope","token",async path=>{
      if(path!=="/workbench/registration") return Response.json(caps);
      times.push(Date.now());
      return Response.json(limited,{status:429,headers:{"Content-Type":"application/problem+json","Retry-After":"19"}});
    },binding);
    await c.capabilities();
    const stop=poll({source:req=>c.registration(req),project:p=>({state:p.policy_epoch,terminal:false,retryAfter:0})},
      assert.fail,e=>out.push([e.status,e.retryAfter]),d);
    try {
      await turn();assert.deepEqual(out,[[429,19000]]);
      if(readPeer) assert.deepEqual(await c.capabilities(),caps);
      d.dispatchEvent(new Event("visibilitychange"));await turn();
      assert.deepEqual(times,[100],"no early repeated physical registration GET");
      t.mock.timers.tick(19000);await turn();
      assert.deepEqual(times,[100,19100]);
    } finally {stop();c.dispose();}
  });
}
