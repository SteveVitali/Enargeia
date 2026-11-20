import assert from 'node:assert/strict';
import {test} from 'node:test';
import {pathToFileURL} from 'node:url';
const {poll,WorkbenchClient}=await import(pathToFileURL(process.env.REVIEW_CLIENT));
for(const action of ['stay','renew and refresh']){
test('two coalesced polls with '+action,{timeout:2000},async()=>{
  const d=Object.assign(new EventTarget(),{hidden:false});
  const binding={stage:'O208',version:'fixture'};
  const page={...binding,items:[],policy_epoch:'replacement'};
  const events=[[],[]];
  let calls=0;
  const c=new WorkbenchClient('scope','first',async(_,init)=>{
    calls++;
    return new Headers(init.headers).get('X-CSRF-Token')==='first'
      ? new Response(null,{status:503,headers:{'Retry-After':'23'}})
      : Response.json(page);
  },binding);
  const stops=events.map((log,i)=>poll(async fresh=>({state:(await c.registration(fresh)).policy_epoch,retryAfter:0,terminal:true}),
    v=>log.push(v.state),e=>{
      log.push([e.status,e.retryAfter]);
      if(i===0 && e.status===503 && action!=='stay'){
        c.reset('replacement','fresh',binding);
        d.dispatchEvent(new Event('visibilitychange'));
      }
    },d));
  try {
    await new Promise(r=>setImmediate(r));
    if(action==='stay'){
      assert.deepEqual(events,[[[503,23000]],[[503,23000]]]);assert.equal(calls,1);
    }else{
      assert.deepEqual(events[1],['replacement']);assert.deepEqual(events[0][0],[503,23000]);
      assert.equal(c.observation('registration').status,200);
    }
  }finally{stops.forEach(s=>s());c.dispose();}
});
}
