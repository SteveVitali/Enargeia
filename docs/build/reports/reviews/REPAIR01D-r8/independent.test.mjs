import assert from 'node:assert/strict';
import test from 'node:test';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { pathToFileURL } from 'node:url';
import { realpathSync } from 'node:fs';

const moduleURL = pathToFileURL(realpathSync(process.env.REVIEW_CLIENT)).href;
const {WorkbenchClient, ReadError, poll} = await import(moduleURL);
console.log('client', moduleURL);
const turn = () => new Promise(resolve => setImmediate(resolve));
const barrier = () => Promise.withResolvers();
const doc = () => Object.assign(new EventTarget(), {hidden:false});
const bind = {stage:'O208', version:'review'};
const reg = { ...bind, items:[], policy_epoch:'same' };
const page = {items:[],next_cursor:null,snapshot_ref:{id:'x',kind:'test',schema_uri:'fixture'},completeness:'complete_in_frame',omission_codes:[],policy_epoch:'same'};
const response = (v, delay=0) => Response.json(v,{headers:{'Retry-After':String(delay)}});
const observe = p => ({state:p.policy_epoch,terminal:false,retryAfter:0});
const failure = e => ({status:e.status, wait:e.retryAfter, problem:e.problem});

test('late subscribers honor wire time even when the projection supplies zero', async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1000});
  const times=[], delivered=[];
  const client = new WorkbenchClient('s','t',async path=>{
    times.push([String(path),Date.now()]);
    return response(page,times.length===1?9:0);
  });
  const params={cursor:'x',limit:2};
  await client.capabilities(params);
  const screen=doc();
  const stops=[0,1].map(i=>poll({
    source:r=>client.capabilities({limit:2,cursor:'x'},r),
    project:p=>({...observe(p),terminal:true}),
  },()=>delivered.push(i),e=>delivered.push(e.status),screen));
  try {
    await turn();
    t.mock.timers.tick(8999); await turn();
    assert.equal(times.length,1,'no repeated GET before the nine-second resource deadline');
    t.mock.timers.tick(1); await turn();
    assert.deepEqual(times.map(x=>x[1]),[1000,10000]);
    assert.deepEqual(delivered,[0,1]);
  } finally {stops.forEach(stop=>stop());client.dispose();}
});

test('one visibility transition preserves an in-flight fresh read of another resource',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1000});
  const screen=doc(), held=barrier(), calls=[], states=[[],[]];
  let aSignal;
  const count={A:0,B:0};
  const client=new WorkbenchClient('s','t',async (path,init)=>{
    const k=new URL(String(path),'http://localhost').searchParams.get('cursor');
    if(!k)return response(page);
    count[k]++; calls.push([k,count[k],Date.now()]);
    if(k==='A'&&count.A===2){aSignal=init.signal;return held.promise;}
    return response(page,k==='B'&&count.B===1?7:0);
  });
  await client.capabilities();
  const stops=['A','B'].map((k,i)=>poll({
    source:req=>client.capabilities({cursor:k},req),
    project:p=>({...observe(p),terminal:count[k]>=2}),
  },v=>states[i].push(v.state),e=>states[i].push(e.status),screen));
  try{
    await turn();
    assert.deepEqual(states,[['same'],['same']]);
    screen.dispatchEvent(new Event('visibilitychange'));
    await turn();
    assert.ok(aSignal&&!aSignal.aborted);
    t.mock.timers.tick(6999);await turn();
    assert.equal(count.B,1);
    t.mock.timers.tick(1);await turn();
    const aborted=aSignal.aborted;
    held.resolve(response(page));await turn();
    console.log('staggered visibility',JSON.stringify({aborted,calls,states}));
    assert.equal(aborted,false,'B becoming due must preserve the current visible A GET');
    assert.deepEqual(states,[['same','same'],['same','same']]);
  }finally{held.resolve(response(page));stops.forEach(stop=>stop());client.dispose();}
});

test('later visible subscribers waiting at first bind both receive the active shared refresh',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1000});
  const screen=doc(), events=[[],[]],calls=[],blocked=barrier();
  const client=new WorkbenchClient('s','t',async ()=>{
    calls.push(Date.now());return response(reg,7);
  },bind);
  await client.registration();
  // Ordinary browser timer tasks have a microtask checkpoint between deliveries.
  const stops=events.map((row,i)=>poll({
    source:req=>client.registration(req),
    project:async p=>{row.push(['project',Date.now()]);if(i===0)await blocked.promise;return observe(p);},
  },()=>row.push(['seen',Date.now()]),e=>row.push(['error',e.status]),screen));
  try{
    const timer=globalThis.setTimeout;let armed=0;
    const stagger=t.mock.method(globalThis,'setTimeout',(fn,ms,...args)=>timer(fn,ms===7000&&++armed===2?7001:ms,...args));
    screen.dispatchEvent(new Event('visibilitychange'));stagger.mock.restore();
    t.mock.timers.tick(7000);await turn();
    t.mock.timers.tick(1);await turn();
    console.log('first-bind peers',JSON.stringify({calls,events}));
    assert.deepEqual(calls,[1000,8000]);
    assert.equal(events[0].length,1);
    const deliveredAtItsWake=events[1].filter(x=>x[0]==='seen').length;
    t.mock.timers.tick(6999);await turn();
    console.log('first-bind second deadline',JSON.stringify({calls,events}));
    assert.equal(deliveredAtItsWake,1,'second visible observer can join while first projection is active');
  }finally{blocked.resolve();stops.forEach(stop=>stop());client.dispose();}
});

for(const mode of ['complete','dispose','replace']){
  test('loopback refused body, shared observers and '+mode,{timeout:5000},async t=>{
    const problem={type:'urn:enargeia:engine:error',status:503,code:'dependency_unavailable',detail:'Waiting',request_id:'r',operation_id:null,retryable:false,next_operation_ids:['look'],field_errors:[{pointer:'/a',code:'field'}]};
    const received=barrier(), ended=barrier();
    let outgoing, deliveredResponse, notices=0, calls=0, replacement=false;
    const server=createServer((req,res)=>{
      calls++;
      if(replacement){
        res.writeHead(200,{'content-type':'application/json'});res.end(JSON.stringify(reg));return;
      }
      outgoing=res;
      res.on('close',()=>ended.resolve(res.writableEnded));
      res.writeHead(503,{'content-type':'application/problem+json','retry-after':'17'});
      res.write(' ');
    });
    server.listen(0,'127.0.0.1');await once(server,'listening');
    const client=new WorkbenchClient('s','t',async (url,init)=>{
      const r=await fetch('http://127.0.0.1:'+server.address().port+url,init);deliveredResponse=r;return r;
    },bind);
    const off=client.onAuthorityChange(()=>{notices++;if(notices===1){client.close();received.resolve();}});
    const screen=doc(), outcomes=[barrier(),barrier()];
    const stops=outcomes.map(o=>poll({source:r=>client.registration(r),project:observe},v=>o.resolve(v),e=>o.resolve(e),screen));
    try{
      const shared=client.registration();assert.equal(shared,client.registration());
      const direct=shared.catch(e=>e);
      await received.promise;await turn();
      assert.equal(deliveredResponse.body.locked,true);
      assert.equal(client.observation('registration'),undefined);
      if(mode==='complete')outgoing.end(JSON.stringify(problem));
      if(mode==='dispose')client.dispose();
      if(mode==='replace'){replacement=true;off();client.reset('new','new-token',bind);assert.deepEqual(await client.registration(),reg);}
      const directError=await direct;
      assert.ok(directError instanceof ReadError);
      const peerResults=await Promise.all(outcomes.map(o=>o.promise));
      const finished=await ended.promise;
      console.log('loopback',mode,JSON.stringify({peerCompleted:finished,direct:directError.status,peers:peerResults.map(e=>e.status),requests:calls}));
      assert.equal(finished,mode==='complete');
      assert.equal(directError.status,mode==='complete'?503:401);
      if(mode==='complete'){
        const changed=directError.problem;changed.field_errors[0].code='local';
        for(const e of peerResults)assert.deepEqual(failure(e),{status:503,wait:17000,problem});
        assert.equal(notices,1);
      }else{
        for(const e of peerResults){assert.equal(e.status,401);assert.equal(e.problem,undefined);}
      }
      assert.equal(calls,mode==='replace'?2:1);
    } finally {
      off();stops.forEach(stop=>stop());client.dispose();server.closeAllConnections();
      await new Promise(resolve=>server.close(resolve));
    }
  });
}

test('typed 429 keeps its capability wait through explicit registration refresh',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:500});
  let calls=0;
  const times=[],events=[];
  const problem={type:'urn:enargeia:engine:error',status:429,code:'capacity',detail:'At capacity',request_id:'r',operation_id:null,retryable:true,next_operation_ids:[],field_errors:[]};
  const client=new WorkbenchClient('s','t',async path=>{
    if(path==='/workbench/registration')return response(reg);
    times.push(Date.now());
    return ++calls===1?Response.json(problem,{status:429,headers:{'Content-Type':'application/problem+json','Retry-After':'12'}}):response(page);
  },bind);
  await client.registration();
  const refused=await client.capabilities({cursor:'q'}).catch(e=>e);
  assert.deepEqual(failure(refused),{status:429,wait:12000,problem});
  await client.registration(true);
  const screen=doc();
  const stop=poll({source:req=>client.capabilities({cursor:'q'},req),project:p=>({...observe(p),terminal:true})},v=>events.push(v.state),e=>events.push(e.status),screen);
  try{
    screen.dispatchEvent(new Event('visibilitychange'));
    t.mock.timers.tick(11999);await turn();
    assert.equal(times.length,1,'manual registration refresh cannot advance the capability deadline');
    t.mock.timers.tick(1);await turn();
    assert.deepEqual(times,[500,12500]);assert.deepEqual(events,['same']);
  }finally{stop();client.dispose();}
});

test('same transition with both peer GETs pending coalesces at their shared deadline',async t=>{
  t.mock.timers.enable({apis:['setTimeout','Date'],now:1000});
  const screen=doc(),held=barrier(),seen=[],calls=[];
  const client=new WorkbenchClient('s','t',async()=>{
    calls.push(Date.now());return calls.length===1?response(reg,7):held.promise;
  },bind);
  await client.registration();
  const stops=[0,1].map(i=>poll({source:req=>client.registration(req),project:p=>({...observe(p),terminal:true})},()=>seen.push(i),e=>seen.push(e.status),screen));
  try{
    screen.dispatchEvent(new Event('visibilitychange'));
    t.mock.timers.tick(7000);await turn();
    assert.deepEqual(calls,[1000,8000]);assert.deepEqual(seen,[]);
    held.resolve(response(reg,7));await turn();assert.deepEqual(seen,[0,1]);
  }finally{held.resolve(response(reg));stops.forEach(stop=>stop());client.dispose();}
});
