const fs=require('node:fs'), {spawn,execFileSync}=require('node:child_process'),path=require('node:path'),{once}=require('node:events'),{createInterface}=require('node:readline'),assert=require('node:assert/strict');
const {chromium}=require('node:module').createRequire(path.resolve('frontend/package.json'))('playwright');
(async()=>{
 const proc=spawn(path.resolve('.venv/bin/python'),['-u','tests/engine/admin/admin01a1/browser_fixture.py'],{stdio:['pipe','pipe','inherit']});const closed=once(proc,'close'), lines=createInterface({input:proc.stdout})[Symbol.asyncIterator]();let b;
 try{
 const {origin}=JSON.parse((await lines.next()).value); b=await chromium.launch();assert.equal(b.version(),'156.0.8078.4');
 const p=await b.newPage({viewport:{width:320,height:800}});
 const measure=()=>p.evaluate(()=>{const span=document.querySelector('[role=alert] span');return {viewport:innerWidth,scroll:document.documentElement.scrollWidth,rootFont:parseFloat(getComputedStyle(document.documentElement).fontSize),alertRight:document.querySelector('[role=alert]')?.getBoundingClientRect().right,spanRight:span?.getBoundingClientRect().right,wrap:span&&getComputedStyle(span).overflowWrap};});
 for(const local of ['evaluation','meaning','operations']){
 await p.goto(origin+'/signin?next=/workbench/'+local);await p.waitForFunction(()=>!!document.querySelector('link[rel=stylesheet]').sheet?.cssRules.length);
 const before=await measure();assert.equal(before.scroll,320);
 await p.getByLabel('Email').fill('reflow@example.invalid');await p.getByLabel('Password',{exact:true}).fill('local fixture entry for reflow');
 await Promise.all([p.waitForNavigation(),p.getByRole('button',{name:'Sign in',exact:true}).click()]);await p.waitForFunction(()=>!!document.querySelector('link[rel=stylesheet]').sheet?.cssRules.length);
 assert.equal(await p.getByRole('alert').getAttribute('data-code'),'authentication_failed');
 const failed=await measure();assert.equal(failed.viewport,320);assert.equal(failed.rootFont,16);assert.ok(failed.spanRight>320&&failed.scroll>320);
 await p.locator('[role=alert] span').evaluate(e=>e.style.overflowWrap='anywhere');
 const wrapped=await measure();assert.equal(wrapped.scroll,320);assert.ok(wrapped.spanRight<=wrapped.alertRight);
 console.log(JSON.stringify({local,before,failed,wrapped}));
 }
 }finally{if(b)await b.close();proc.stdin.end();assert.equal((await closed)[0],0);}
})().catch(e=>{console.error(e);process.exitCode=1;});
