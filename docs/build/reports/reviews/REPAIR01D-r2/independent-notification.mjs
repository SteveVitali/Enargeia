import assert from "node:assert/strict";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const moduleURL=pathToFileURL(resolve("src/client.ts")).href;
const {WorkbenchClient,ReadError}=await import(moduleURL);
console.log(moduleURL);
const binding={stage:"O208",version:"scope-fixture"};
const page={...binding,policy_epoch:"one",items:[]};
const problem={type:"urn:enargeia:engine:error",status:503,code:"current_authority_unknown",detail:"Witness unavailable.",request_id:"fixture",operation_id:"arch_c01_4",retryable:false,next_operation_ids:[],field_errors:[]};
const variant=process.argv[2];
let controller,calls=0,cancels=0,changes=0;
const attached=Promise.withResolvers();
const client=new WorkbenchClient("fixture","masked",async () => {
  if (++calls === 1) return Response.json(page);
  return new Response(new ReadableStream({
    pull(c){controller=c;attached.resolve();},
    cancel(){cancels++;},
  },{highWaterMark:0}),{status:503,headers:{"Content-Type":"application/problem+json","Retry-After":"19"}});
},binding);
assert.deepEqual(await client.registration(),page);
client.onAuthorityChange(()=>{changes++;client.close();});
const settled=client.registration().catch(err=>err);
await attached.promise;
if (variant!=="uninterrupted") {
 const denied=await client.registration(variant==="fresh").catch(err=>err);
 assert.equal(denied.status,401);
}
if (!cancels) {controller.enqueue(new TextEncoder().encode(JSON.stringify(problem)));controller.close();}
const error=await settled;
console.log({variant,calls,changes,cancels,status:error.status,code:error.problem?.code,delay:error.retryAfter});
assert.equal(calls,2);assert.equal(changes,1);
assert.ok(error instanceof ReadError);
assert.equal(error.status,503);
assert.deepEqual(error.problem,problem);
assert.equal(error.retryAfter,19000);
assert.equal(cancels,0);
client.dispose();
