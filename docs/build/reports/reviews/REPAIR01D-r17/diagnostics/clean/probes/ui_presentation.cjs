const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {execFileSync} = require('node:child_process');
const {createRequire} = require('node:module');
const {createHash} = require('node:crypto');
const project=process.cwd(), frontend=path.join(project,'frontend'), p=__dirname;
const local=createRequire(path.join(frontend,'package.json'));
const {chromium}=local('playwright'), esbuild=local('esbuild'), axe=local('axe-core');
const head=f=>fs.readFileSync(path.join(frontend,'src',f),'utf8');
const base=f=>execFileSync('git',['show','e9535cd1e18c1c8bf30048ec291bc3cbb3acc3bd:frontend/src/'+f],{encoding:'utf8'});
async function compile(label,file,source,client){
 const dir=path.join(p,'assets',label); fs.mkdirSync(dir,{recursive:true});
 const options={stdin:{contents:source,sourcefile:file,loader:file.endsWith('tsx')?'tsx':'ts',resolveDir:path.join(frontend,'src')},bundle:true,minify:true,format:'esm',target:'es2022',jsx:'automatic',outfile:path.join(dir,file==='account.ts'?'account.js':'shell.js')};
 if(client)options.plugins=[{name:'local-client-input',setup(b){b.onLoad({filter:/\/client\.ts$/},args=>({contents:client,loader:'ts',resolveDir:path.dirname(args.path)}));}}];
 await esbuild.build(options);
 const asset=fs.readFileSync(options.outfile);
 console.log('asset',label,file,createHash('sha256').update(asset).digest('hex'));
 return asset.toString();
}
const stub='<!doctype html><html lang="en"><head><title>Workbench</title><meta name="csrf-token" content="fixture"></head><body><main><h1>Workbench</h1><div id="workbench" data-realm="fixture" data-scope="fixture" data-module="meaning" data-catalog-stage="S" data-catalog-version="V"></div></main></body></html>';
const getHtml=n=>fs.readFileSync(path.join(p,n+'.html'),'utf8');
const dataJSON=(status,obj,mime='application/json')=>({status,contentType:mime,body:JSON.stringify(obj)});
const problem=(status,code)=>dataJSON(status,{type:'urn:enargeia:engine:error',status,code,detail:'withheld-fixture-detail',request_id:'req_fixture',operation_id:null,retryable:false,next_operation_ids:[],field_errors:[]},'application/problem+json');
async function main(){
 const browser=await chromium.launch();
 try{
  assert.equal(browser.version(),'156.0.8078.4');
  console.log('chromium',browser.version(),local.resolve('playwright'),process.version);
  const page=await browser.newPage();
  /* previously exercised
  const ack=JSON.parse(fs.readFileSync(path.join(p,'ack-cases.json')));
  for(const row of ack){await page.setContent(row.html);const s=page.getByRole('status');assert.equal((await s.getAttribute('data-request'))===row.rid,row.accepted);assert.equal(await s.getAttribute('data-generation'),row.gen);}
  console.log('Chromium attribute preservation',ack.length);
  const source=head('account.ts');
  const variants={head:source,prior:base('account.ts'),inputEventOnly:source.replace('event instanceof InputEvent && hasLineBreak(event)','event instanceof InputEvent && /[\\r\\n]/.test(event.data ?? "")')};
  assert.notEqual(variants.head,variants.inputEventOnly);
  for(const [name,src] of Object.entries(variants)){
   const script=await compile(name,'account.ts',src);
   for(const form of ['signup','signin','recover','reauth']){
    const field=page.locator('[data-password-entry]');
    await page.setContent(getHtml(form));await page.addScriptTag({content:script,type:'module'});
    const observed=await field.evaluate(el=>{
      const value='manager supplied single line 🛰';el.value=value;el.dispatchEvent(new InputEvent('input',{data:value}));
      const neighbor=el.checkValidity()&&el.value===value;
      const transfer=new DataTransfer();transfer.setData('text/plain','two\r\nlines');
      el.dispatchEvent(new InputEvent('input',{inputType:'insertReplacementText',dataTransfer:transfer}));
      return [neighbor,el.value==='',el.validity.customError];
    });
    assert.deepEqual(observed,[true,name==='head',name==='head'],name+' '+form);
   }
   console.log(name,'four forms, unchanged single-line positive; replacement:',name==='head'?'cleared and invalid':'expected comparison failed');
  }
  */
  // Local synthetic document and response presentation only. No identity or server actions.
  const shell=head('index.tsx'), client=head('client.ts');
  const menus=[
    ['empty',dataJSON(200,{version:'V',stage:'S',policy_epoch:'epoch',items:[]}),/Current registration checked/,true],
    ['transport',dataJSON(403,{code:'origin_rejected'}),/could not be verified/,false],
    ['session',dataJSON(403,{code:'csrf_rejected'}),/Reload this page/,false],
    ['browser',dataJSON(403,{code:'fetch_metadata_required'}),/same-origin referrer/,false],
    ['permission',problem(403,'forbidden'),/access is restricted/,false],
    ['dependency',problem(503,'dependency_unavailable'),/service is unavailable/,false],
    ['authority',problem(503,'current_authority_unknown'),/current-control witness/,false],
    ['short-utf8',{status:200,contentType:'application/json',body:Buffer.from([34,0xe2,0x82])},/response could not be verified/i,false],
    ['wrong-media',dataJSON(403,{code:'csrf_rejected'},'text/plain'),/could not be verified/,false],
    ['identity',problem(401,'unauthenticated'),/Sign in again/,false],
    ['absence',problem(404,'absent'),/inaccessible or absent/,false],
  ];
  const swap=(from,to)=>{assert.equal(shell.split(from).length,2);return shell.replace(from,to);};
  const equivalent=[
   ['empty-copy',swap('No operations are available in this registration.','Operation search requires current access.'),client],
   ['other-403-copy',swap('return error.problem?.code === "forbidden" ? "restricted" : "unverified";','return error.problem?.code === "forbidden" ? "restricted" : "sessionCheck";'),client],
   ['authority-copy',swap('return "unavailable";','return "dependency";'),client],
   ['ambiguous-503-copy',swap('return "unverified";\n  }','return "dependency";\n  }'),client],
  ];
  menus.push(['ambiguous503',dataJSON(503,{code:'dependency_unavailable'}),/could not be verified/,false]);
  const expectedMiss={'empty-copy':new Set(['empty']),'other-403-copy':new Set(['transport','wrong-media']),'authority-copy':new Set(['authority']),'ambiguous-503-copy':new Set(['ambiguous503'])};
  for(const [label,src,adapter] of equivalent){
   const bundle=await compile(label,'index.tsx',src,adapter);
   for(const [tag,response,expected,observed] of menus){
    const doc=await browser.newPage();
    try{
     await doc.route('**/*',r=>{const u=new URL(r.request().url());if(u.origin!=='http://localhost:8123')return r.abort();return r.fulfill(u.pathname==='/workbench/registration'?response:{status:200,contentType:'text/html',body:stub});});
     await doc.goto('http://localhost:8123/workbench/meaning');
     await doc.addScriptTag({content:bundle,type:'module'});
     await doc.waitForFunction(()=>{const s=document.querySelector('[role="status"]');return s&&!s.textContent.includes('Checking current access');});
     const msg=await doc.getByRole('status').innerText();
     const empty=tag!=='empty'||(await doc.locator('main').innerText()).includes('No operations are available in this registration.');
     const exact=empty&&expected.test(msg);
     assert.equal(exact,!expectedMiss[label]?.has(tag),[label,tag,msg].join(' '));
     assert.equal(await doc.locator('time').count(),Number(observed));
     assert.equal(await doc.getByText('withheld-fixture-detail').count(),0);
     if(label==='head'&&tag==='identity')assert.equal(await doc.getByRole('link',{name:'Sign in again'}).getAttribute('href'),'/signin?next=%2Fworkbench%2Fmeaning');
    }finally{await doc.close();}
   }
   console.log(label,'12 response comparisons including untouched neighbors; expected mismatches:',[...(expectedMiss[label]||[])].join(',')||'none');
  }
 }finally{await browser.close();}
}
main().catch(e=>{console.error(e);process.exitCode=1;});
