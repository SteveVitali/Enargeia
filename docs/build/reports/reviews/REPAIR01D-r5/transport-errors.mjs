import { test } from "node:test";
import assert from "node:assert/strict";
import {resolve} from "node:path";
import {pathToFileURL} from "node:url";
const moduleURL=pathToFileURL(resolve("frontend/src/client.ts"));
const {poll,WorkbenchClient}=await import(moduleURL);
console.log("Imported", moduleURL.href);
for (const annotate of [false,true]) {
  test("coalesced network error; first observer annotates="+annotate,async()=>{
    const doc=Object.assign(new EventTarget(),{hidden:false});
    let requests=0;
    const client=new WorkbenchClient("fixture","token",async()=>{
      ++requests;
      throw new TypeError("Network request failed");
    },{stage:"O208",version:"fixture"});
    const messages=[];
    const stops=[0,1].map(i=>poll({
      source:req=>client.registration(req),
      project:()=>({state:"unknown",terminal:false,retryAfter:0})
    },assert.fail,error=>{
      messages.push(error.message);
      if (i===0 && annotate) {
        // A consumer annotates its own diagnostic for display.
        Reflect.set(error,"message","Overview temporarily unavailable");
      }
    },doc));
    try {
      await new Promise(ok=>setImmediate(ok));
      assert.equal(requests,1);
      console.log(JSON.stringify({annotate,requests,messages}));
      assert.deepEqual(messages,["Network request failed","Network request failed"]);
    } finally { stops.forEach(s=>s()); client.dispose(); }
  });
}
