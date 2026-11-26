import { test } from "node:test";
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";
const url = pathToFileURL(resolve(process.env.REVIEW_MODULE || "frontend/src/client.ts"));
console.log("Loaded client", url.href);
const { WorkbenchClient, ReadError, poll } = await import(url);
const binding = { stage: "O208", version: "probe" };
const cap = { items: [], next_cursor: null, snapshot_ref: { schema_uri: "example", kind: "fixture", id: "one" }, completeness: "partial", omission_codes: ["one", "two"], policy_epoch: "p" };
const page = { ...binding, items: [], policy_epoch: "p" };
const reply = body => Response.json(body);
const turn = () => new Promise(ok => setImmediate(ok));
const doc = () => Object.assign(new EventTarget(), { hidden: false });
const visible = v => v.dispatchEvent(new Event("visibilitychange"));
const problem = status => ({type:"urn:enargeia:engine:error",status,code:({503:"dependency_unavailable",403:"forbidden",401:"unauthenticated",404:"absent"})[status],detail:"Synthetic service status",request_id:"r",operation_id:null,retryable:false,next_operation_ids:["read"],field_errors:[{pointer:"/x",code:"pending"}]});
const refusal = status => new Response(JSON.stringify(problem(status)), { status, headers: {"Content-Type":"application/problem+json","Retry-After":"13"} });
const details = e => { assert.ok(e instanceof ReadError); return [e.status,e.retryAfter,e.problem?.code ?? null]; };
const expected = status => [status,13000,problem(status).code];
class Summary {
  #label;
  constructor(label) { this.#label=label; }
  get state() { return this.#label; }
  get terminal() { return false; }
  get retryAfter() { return 0; }
  describe() { return this.#label; }
}
for (const prefix of [false,true]) {
  for (const status of [401,403,404,503]) {
    test(`terminal diagnostic prior successful contribution=${prefix}, HTTP ${status}`, async () => {
      let refused = true, notices = 0;
      const client = new WorkbenchClient("fixture","token",async path => path === "/workbench/registration" ? refused ? refusal(status) : reply(page) : reply(cap),binding);
      const off = client.onAuthorityChange(() => { ++notices; client.close(); });
      const observed = Promise.withResolvers();
      const stop = poll(async request => {
        if (prefix) await client.capabilities({},request);
        await client.registration(request);
        return new Summary("successful");
      }, observed.resolve, observed.resolve, doc());
      try {
        const outcome = details(await observed.promise);
        const later = Promise.withResolvers();
        const other = poll({source:r=>client.registration(r),project:p=>new Summary(p.policy_epoch)},later.resolve,later.resolve,doc());
        try {
          const next = details(await later.promise);
          assert.deepEqual(next, expected(status));
          assert.equal(notices,1);
          off();
          refused=false;
          client.reset("renewed fixture","fresh",binding);
          assert.deepEqual(await client.registration(),page);
          console.log(JSON.stringify({prefix,status,original:outcome,subsequent:next,replacement:"200"}));
          assert.deepEqual(outcome, expected(status));
        } finally { other(); }
      } finally { stop(); off(); client.dispose(); }
    });
  }
}
for (const n of [1,2]) {
  test(`one document visibility transition with ${n} subscribers`, async () => {
    let calls=0;
    const client = new WorkbenchClient("fixture","token",async()=>{ ++calls; return reply(page); },binding);
    const view=doc();
    const events=Array.from({length:n},()=>[]);
    const stops=events.map(list=>poll({source:r=>client.registration(r),project:async p=>new Summary(p.policy_epoch)},v=>list.push(v.describe()),e=>list.push(details(e)[0]),view));
    try {
      await turn();
      assert.equal(calls,1);
      view.hidden=true; visible(view);
      view.hidden=false; visible(view);
      await turn();
      console.log(JSON.stringify({subscribers:n,physicalReads:calls,events}));
      assert.deepEqual(events,Array.from({length:n},()=>["p","p"]));
      assert.equal(calls,2);
    } finally { stops.forEach(stop=>stop()); client.dispose(); }
  });
}
test("shared caller retains original omission order", async () => {
  let count=0;
  const c=new WorkbenchClient("fixture","token",async()=>{ ++count; return reply(cap); });
  try {
    const a=c.capabilities(), b=c.capabilities();
    assert.equal(a,b);
    const first=await a;
    try { Array.prototype.reverse.call(first.omission_codes); } catch (e) { assert.ok(e instanceof TypeError); }
    assert.equal(count,1);
    assert.deepEqual((await b).omission_codes, ["one","two"]);
  } finally { c.dispose(); }
});
test("stopped and current projections retain their separate scheduling lifetimes",async t=>{
  t.mock.timers.enable({apis:["setTimeout","Date"],now:100});
  const view=doc(),times=[];
  let state="waiting";
  const stop=poll({standalone:async()=>({state,terminal:false,retryAfter:11000})},v=>{
    times.push(Date.now());
    if (times.length===1) { v.retryAfter=0; queueMicrotask(()=>visible(view)); }
  },assert.fail,view);
  try {
    await turn(); t.mock.timers.tick(10999); await turn(); assert.deepEqual(times,[100]);
    state="active"; t.mock.timers.tick(1); await turn(); assert.deepEqual(times,[100,11100]);
    stop(); visible(view); t.mock.timers.tick(90000); await turn(); assert.equal(times.length,2);
  } finally {stop();}
});
