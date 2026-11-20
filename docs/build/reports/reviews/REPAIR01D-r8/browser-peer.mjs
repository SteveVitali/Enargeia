import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {once} from 'node:events';
import {createHash} from 'node:crypto';
import {createRequire} from 'node:module';
import {realpathSync} from 'node:fs';
import {resolve} from 'node:path';

const project=realpathSync('diagnostics/detached/worktree/frontend');
const require=createRequire(resolve(project,'package.json'));
const {chromium}=require('@playwright/test');
const {build}=require('esbuild');
const built=await build({entryPoints:[resolve(project,'src/client.ts')],format:'esm',bundle:true,write:false,logLevel:'silent'});
const moduleBytes=Buffer.from(built.outputFiles[0].contents);
const originDigest=createHash('sha256').update(moduleBytes).digest('hex');
const body={items:[],next_cursor:null,snapshot_ref:{id:'x',kind:'fixture',schema_uri:'test'},completeness:'complete_in_frame',omission_codes:[],policy_epoch:'same'};
const calls={A:0,B:0};
let held,peerClosed=false;
const server=createServer((req,res)=>{
  const url=new URL(req.url,'http://localhost');
  if(url.pathname==='/'){res.end('<title>Poll timing fixture</title>');return;}
  if(url.pathname==='/client.js'){res.writeHead(200,{'content-type':'text/javascript'});res.end(moduleBytes);return;}
  if(url.pathname!=='/v1/engine/capabilities'){res.writeHead(404);res.end();return;}
  const key=url.searchParams.get('cursor');
  res.setHeader('content-type','application/json');
  if(key==='A'&&++calls.A===2){
    held=res;res.on('close',()=>{if(!res.writableEnded)peerClosed=true;});
    res.write(' ');return;
  }
  if(key==='B'&&++calls.B===1)res.setHeader('Retry-After',process.env.REVIEW_B_WAIT??'1');
  res.end(JSON.stringify(body));
});
server.listen(0,'127.0.0.1');await once(server,'listening');
let browser;
try{
  browser=await chromium.launch();const page=await browser.newPage();
  const base='http://127.0.0.1:'+server.address().port;await page.goto(base);
  console.log('chromium',browser.version(),'module sha256',originDigest,'source',resolve(project,'src/client.ts'));
  await page.evaluate(async()=>{
    const {WorkbenchClient,poll}=await import('/client.js');
    const client=new WorkbenchClient('fixture','fixture');
    await client.capabilities();
    const results=window.outcomes=[[],[]];
    const stops=['A','B'].map((cursor,i)=>poll({
      source:req=>client.capabilities({cursor},req),
      project:p=>({state:p.policy_epoch,terminal:results[i].length>0,retryAfter:0}),
    },v=>results[i].push(v.state),e=>results[i].push(e.status),document));
    window.cleanup=()=>{stops.forEach(stop=>stop());client.dispose();};
  });
  await page.waitForFunction(()=>window.outcomes.every(o=>o.length===1));
  await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
  await page.waitForFunction(()=>window.outcomes[1].length===2);
  const beforeRelease=await page.evaluate(()=>window.outcomes);
  assert.ok(held);
  const beforeEnd=peerClosed;
  if(!held.destroyed)held.end(JSON.stringify(body));
  await page.waitForFunction(()=>window.outcomes[0].length===2);
  const outcomes=await page.evaluate(()=>window.outcomes);
  console.log(JSON.stringify({calls,beforeRelease,serverSawPeerCloseBeforeEnd:beforeEnd,outcomes}));
  await page.evaluate(()=>window.cleanup());
  assert.deepEqual(outcomes,[['same','same'],['same','same']],'both same-epoch resources should complete the one visible transition');
}finally{
  if(held&&!held.destroyed)held.end();
  if(browser)await browser.close();
  server.closeAllConnections();await new Promise(resolve=>server.close(resolve));
}
