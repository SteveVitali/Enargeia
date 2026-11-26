import assert from 'node:assert/strict';
import {test} from 'node:test';
import {pathToFileURL} from 'node:url';
const url=pathToFileURL(process.env.REVIEW_CLIENT);
const {WorkbenchClient,poll}=await import(url);
console.info('subject',url.href);
const binding={stage:'O208',version:'recheck-fixture'};
const page={...binding,items:[],policy_epoch:'next'};
const problem={type:'urn:enargeia:engine:error',status:503,code:'dependency_unavailable',detail:'Service is unavailable.',request_id:'first synthetic request',operation_id:null,retryable:false,next_operation_ids:['check_status'],field_errors:[]};
const failure=()=>new Response(JSON.stringify(problem),{status:503,headers:{'Content-Type':'application/problem+json','Retry-After':'23'}});
const document=()=>Object.assign(new EventTarget(),{hidden:false});
const read=c=>async fresh=>({state:(await c.registration(fresh)).policy_epoch,terminal:true,retryAfter:0});
test('replacement before another coalesced poll presents its diagnostic',{timeout:2000},async()=>{
 let physical=0;
 const c=new WorkbenchClient('first','first',async(_,opts)=>{
   physical++;
   return new Headers(opts.headers).get('X-CSRF-Token')==='fresh'?Response.json(page):failure();
 },binding);
 const seen=[];
 const doc=document();
 const observer=Promise.withResolvers();
 let replacement;
 const first=poll(read(c),()=>assert.fail('first read should receive the 503'),error=>{
   seen.push(['first',error.status,error.problem?.request_id]);c.reset('replacement','fresh',binding);
   replacement=c.registration();
 },doc);
 const second=poll(read(c),()=>assert.fail('first read should receive the 503'),error=>{
   seen.push(['second',error.status,error.problem?.request_id]);observer.resolve(error);
 },doc);
 try{
   const secondError=await observer.promise;
   assert.deepEqual(await replacement,page);
   assert.equal(physical,2);
   console.info('deliveries',JSON.stringify(seen),'replacement status',c.observation('registration').status);
   assert.equal(secondError.problem,undefined,'previous session diagnostic was delivered after replacement');
 }finally{first();second();c.dispose();}
});
test('later poll receives the original wire Problem after direct caller consumes its next actions',{timeout:2000},async()=>{
 let physical=0;
 const c=new WorkbenchClient('scope','token',async()=>{physical++;return failure()},binding);
 const e=await c.registration().catch(e=>e);
 assert.deepEqual(e.problem,problem);
 // Consume the caller's own typed list, as a presentation queue. This is a mutable string[].
 assert.equal(e.problem.next_operation_ids.shift(),'check_status');
 const result=Promise.withResolvers();
 const stop=poll(read(c),()=>assert.fail('stopped scope'),error=>result.resolve(error),document());
 try{
   const reported=await result.promise;
   assert.equal(physical,1);assert.equal(reported.status,503);assert.equal(reported.retryAfter,23000);
   assert.deepEqual(reported.problem,problem,'a later independent reader should see the original server diagnostic');
 }finally{stop();c.dispose();}
});
