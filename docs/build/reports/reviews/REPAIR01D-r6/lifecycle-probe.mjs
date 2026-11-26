import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
import { test } from "node:test";

const moduleURL = pathToFileURL(resolve(process.env.REVIEW_CLIENT ?? "frontend/src/client.ts"));
const { WorkbenchClient, poll } = await import(moduleURL);
console.info("Product module", moduleURL.href);
const binding = {stage:"O208", version:"review-fixture"};
const reg = { ...binding, policy_epoch:"1", items:[] };
const page = { policy_epoch:"1", items:[], next_cursor:null, omission_codes:[], completeness:"complete_in_frame", snapshot_ref:{schema_uri:"test",kind:"synthetic",id:"fixture"} };
const http = body => Response.json(body);
const turn = () => new Promise(resolve => setImmediate(resolve));
const doc = () => Object.assign(new EventTarget(), {hidden:false});
const visible = d => d.dispatchEvent(new Event("visibilitychange"));
const barrier = () => Promise.withResolvers();
const code = { type:"urn:enargeia:engine:error", status:429, code:"capacity", detail:"Please wait", request_id:"unrelated-resource-fixture", operation_id:null, retryable:true, field_errors:[], next_operation_ids:[] };
const busy = () => new Response(JSON.stringify(code), { status:429, headers:{"Content-Type":"application/problem+json","Retry-After":"19"} });

for (const leave of [false,true]) {
  test("visible subscribers share the same read with early subscriber terminal="+leave, async () => {
    const d=doc(), delayed=barrier();
    let calls=0;
    const events=[[],[]];
    const c=new WorkbenchClient("scope","token",async () => { calls++; return http(reg); },binding);
    const stops=events.map((events,i) => poll(async req => {
      if(i===1 && req.fresh) await delayed.promise;
      const v=await c.registration(req);
      return {state:v.policy_epoch,terminal:leave && req.fresh,retryAfter:0};
    }, v=>events.push(v.state), e=>events.push(e.status), d));
    try {
      await turn(); visible(d); await turn();
      assert.deepEqual(events,[["1","1"],["1"]]);
      delayed.resolve(); await turn();
      assert.deepEqual(events,[["1","1"],["1","1"]]);
      assert.equal(calls,2,"initial shared GET plus one GET for the visible transition");
    } finally { delayed.resolve(); stops.forEach(f=>f()); c.dispose(); }
  });
}

for (const shape of ["Error","object"]) {
  test("direct coalesced "+shape+" transport failures preserve independent details",async () => {
    const original=shape==="Error"?new TypeError("offline",{cause:{attempts:[1]}}):{cause:{attempts:[1]}};
    let gets=0;
    const c=new WorkbenchClient("scope","token",async () => {gets++;throw original;},binding);
    try {
      const first=c.registration(), second=c.registration();
      assert.equal(first,second);
      await first.catch(e=>e.cause.attempts.pop());
      assert.deepEqual(original.cause.attempts,[1],"transport retains its own failure");
      const remaining=await second.catch(e=>e.cause.attempts);
      assert.equal(gets,1);
      assert.deepEqual(remaining,[1],"later direct observer sees the original detail");
    } finally {c.dispose();}
  });
}

for (const composition of ["serial","parallel"]) {
  test("compound "+composition+" registration failure retains the 429 directive",async () => {
    const pending=barrier(), started=barrier();
    let stall=false;
    const c=new WorkbenchClient("scope","token",async path=>{
      if(path==="/workbench/registration") return busy();
      if(stall) {started.resolve();return pending.promise;}
      return http(page);
    },binding);
    // Establish the existing epoch. Isolate failure handling from first-epoch invalidation.
    await c.capabilities();
    const seen=[], d=doc();
    const stop=poll(async req=>{
      if(composition==="serial") { await c.capabilities({},req); await c.registration(req); }
      else {
        stall=true;
        const slow=c.capabilities({},req);
        await started.promise;
        await Promise.all([slow,c.registration(req)]);
      }
      return {state:"complete",terminal:true,retryAfter:0};
    },v=>seen.push(v),e=>seen.push([e.status,e.retryAfter,e.problem?.request_id]),d);
    try {
      await turn();
      assert.deepEqual(seen,[[429,19000,code.request_id]]);
    } finally { stop(); c.dispose(); pending.resolve(http(page)); await turn(); }
  });
}

for(const sibling of [false,true]) {
  test("resource backoff survives an unrelated registration transport failure="+sibling,async t=>{
    t.mock.timers.enable({apis:["setTimeout","Date"],now:100});
    const d=doc(); let getCount=0, registrationFails=false;
    const c=new WorkbenchClient("scope","token",async path=>{
      if (path==="/workbench/registration") {
        if(registrationFails) throw new TypeError("offline");
        return http(reg);
      }
      getCount++;return busy();
    },binding);
    await c.registration();
    const events=[];
    const stop=poll(async req=>{await c.capabilities({},req);return {state:"unexpected",terminal:true,retryAfter:0};},
      assert.fail,e=>events.push([e.status,e.retryAfter]),d);
    try {
      await turn(); assert.deepEqual(events,[[429,19000]]);
      if(sibling) { registrationFails=true; await assert.rejects(c.registration(),TypeError); }
      visible(d); await turn();
      assert.equal(getCount,1,"same-session page has 19s remaining on its server deadline");
      t.mock.timers.tick(19000); await turn();
      assert.equal(getCount,2);
    } finally { stop(); c.dispose(); }
  });
}
