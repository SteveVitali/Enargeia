import {test} from "node:test";
import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";

const moduleURL = pathToFileURL(resolve(process.env.CLIENT_MODULE)).href;
const {WorkbenchClient, poll, ReadError} = await import(moduleURL);
console.info("client", moduleURL);
const clockTurn = () => new Promise(done => setImmediate(done));
const gate = () => Promise.withResolvers();
const doc = () => Object.assign(new EventTarget(), {hidden:false});
const visible = target => target.dispatchEvent(new Event("visibilitychange"));
const wire = label => Response.json({
  items: [], next_cursor:null, snapshot_ref:{schema_uri:"fixture",kind:"page",id:label},
  completeness:"complete_in_frame", omission_codes:[], policy_epoch:"same",
});
const observation = (page, terminal=false) => ({
  state:page.snapshot_ref.id, terminal, retryAfter:0,
});
const status = e => {assert.ok(e instanceof ReadError); return e.status;};

for (const variant of ["same order","reversed order","different cursor"]) {
  test("visibility supersedes the delayed projection: "+variant, async () => {
    const resumed = doc();
    const held = gate();
    const ready = gate();
    const oldEvents = [], newEvents = [], paths=[];
    const client = new WorkbenchClient("one","token", async url => {
      paths.push(String(url));
      return wire("page-"+paths.length);
    });
    const stopPeer = poll(async request => {
      const params = !request.fresh ? {cursor:"initial"} :
        variant === "same order" ? {cursor:"record",limit:2} :
        {limit:2,cursor:variant === "different cursor" ? "unrelated" : "record"};
      return observation(await client.capabilities(params, request),request.fresh);
    }, v => newEvents.push(v.state), e => newEvents.push(status(e)), resumed);
    await clockTurn();
    const stopOld = poll({
      source: req => client.capabilities({cursor:"record",limit:2},req),
      project: async page => {
        ready.resolve();
        await held.promise;
        return observation(page,true);
      }
    }, v => oldEvents.push(v.state), e => oldEvents.push(status(e)), doc());
    try {
      await ready.promise;
      visible(resumed);
      await clockTurn();
      held.resolve();
      await clockTurn();
      assert.deepEqual(newEvents,["page-1","page-3"]);
      console.info(variant, {paths,oldEvents,newEvents});
      assert.deepEqual(oldEvents,variant === "different cursor" ? ["page-2"] : [409],
        "Only a different cursor may still present page-2 after page-3");
    } finally {
      held.resolve();stopPeer();stopOld();client.dispose();
    }
  });
}

test("an earlier visibility event may join the still-running later GET",async()=>{
  const targets=[doc(),doc()], flags=[[],[]], observed=[[],[]];
  const olderMayBind=gate(), pending=gate(), transport=[];
  const client=new WorkbenchClient("one","token",async (_,init)=>{
    transport.push(init.signal);
    if (transport.length>1) await pending.promise;
    return wire("read");
  });
  const stops=targets.map((target,i)=>poll(async req=>{
    flags[i].push(req.fresh);
    if (!i && req.fresh) await olderMayBind.promise;
    return observation(await client.capabilities({},req),req.fresh);
  },v=>observed[i].push(v.state),e=>observed[i].push(status(e)),target));
  try {
    await clockTurn();
    assert.equal(transport.length,1);
    visible(targets[0]);visible(targets[1]);
    olderMayBind.resolve();
    await clockTurn();
    assert.equal(transport.length,2,"one resumed GET should satisfy both visibility requests");
    assert.equal(transport[1].aborted,false);
    pending.resolve();await clockTurn();
    assert.deepEqual(flags,[[false,true],[false,true]]);
    assert.deepEqual(observed,[["read","read"],["read","read"]]);
  } finally {pending.resolve();olderMayBind.resolve();stops.forEach(stop=>stop());client.dispose();}
});

test("pending and settled refusal stays typed for independent poll consumers",async()=>{
  const opened=gate(), body=gate(), group=doc(), seen=[], binding={stage:"O208",version:"v"};
  const problem={type:"urn:enargeia:engine:error",status:503,code:"dependency_unavailable",
    detail:"Unavailable",request_id:"fixture",operation_id:null,retryable:false,
    field_errors:[{pointer:"/data",code:"dependency"}],next_operation_ids:["check"]};
  let n=0, notices=0;
  const client=new WorkbenchClient("one","token",async()=>{
    if (++n>1) return Response.json({...binding,items:[],policy_epoch:"next"});
    return new Response(new ReadableStream({async pull(c){
      opened.resolve();await body.promise;
      c.enqueue(new TextEncoder().encode(JSON.stringify(problem)));c.close();
    }},{highWaterMark:0}),{status:503,headers:{"Content-Type":"application/problem+json","Retry-After":"12"}});
  },binding);
  const off=client.onAuthorityChange(()=>{notices++;client.close();});
  const subscribe=()=>poll({source:req=>client.registration(req),project:()=>assert.fail()},
    assert.fail,e=>{
      seen.push([status(e), e.retryAfter, e.problem.field_errors[0].code]);
      e.problem.field_errors[0].code="consumed";
    },group);
  const stops=[subscribe(),subscribe()];
  try {
    await opened.promise;
    visible(group);await clockTurn();
    assert.deepEqual(seen,[]);
    body.resolve();await clockTurn();stops.push(subscribe());await clockTurn();
    assert.deepEqual(seen,Array(3).fill([503,12000,"dependency"]));
    assert.equal(notices,1);assert.equal(n,1);
    off();client.reset("new","new-token",binding);
    assert.equal((await client.registration()).policy_epoch,"next");
  } finally {body.resolve();off();stops.forEach(stop=>stop());client.dispose();}
});
