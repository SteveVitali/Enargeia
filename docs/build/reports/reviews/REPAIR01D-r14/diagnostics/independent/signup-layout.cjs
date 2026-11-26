const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {once}=require('node:events');
const {readFileSync}=require('node:fs');
const {resolve,join}=require('node:path');
const {createInterface}=require('node:readline');
const source = p=>require(require.resolve(p,{paths:[resolve('frontend')]}));
const {chromium}=source('playwright');
const issues=[];
const expectedText=process.env.EXPECTED_DISCLOSURE;
(async()=>{
 const server=spawn(resolve('.venv/bin/python'),['-u',join(process.argv[2],'signup_server.py')],{stdio:['pipe','pipe','inherit']});
 const wait=once(server,'close'); const lines=createInterface({input:server.stdout})[Symbol.asyncIterator]();
 async function read(){const v=await lines.next();assert(!v.done);return JSON.parse(v.value);}
 async function config(name){server.stdin.write(name+'\n');return await read();}
 let browser;
 try{
  const {origin,accounts}=await read(); console.log('server owner',accounts);
  browser=await chromium.launch();
  const ctx=await browser.newContext({viewport:{width:320,height:800}});
  await ctx.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
  const page=await ctx.newPage();
  for(const name of ['absent','other','alias','original']){
   const before=await config(name);const usable=['alias','original'].includes(name);
   const nav=await page.goto(origin+'/signup');
   assert.equal(nav.status(),200); assert.match(nav.headers()['cache-control'],/no-store/);
   const text=page.locator('main > p').last(); const button=page.getByRole('button',{name:'Create your account'});
   assert(await text.isVisible());assert.equal(await text.textContent(),usable?expectedText:'Account terms are unavailable. Try signing up again later.');
   assert(await text.evaluate(el=>Boolean(el.compareDocumentPosition(document.querySelector('form button')) & Node.DOCUMENT_POSITION_FOLLOWING)));
   const hidden=JSON.parse(await page.locator('[name=privacy_terms_ref]').inputValue());
   assert.deepEqual(hidden,usable?Object.fromEntries(['kind','id','version','digest'].map((k,i)=>[k,before.terms[i]])):null);
   assert.equal(await button.isEnabled(),usable);
   await page.evaluate(source('axe-core').source);
   for(const [width,scale] of [[320,'100%'],[720,'200%'],[320,'200%']]){
    await page.setViewportSize({width,height:800});
    const layout=await page.evaluate(s=>{document.documentElement.style.fontSize=s;return {width:document.documentElement.scrollWidth,viewport:innerWidth,size:getComputedStyle(document.querySelector('main > p')).fontSize};},scale);
    console.log('layout',name,scale,JSON.stringify(layout));
    if(layout.width>layout.viewport){
     const outside=await page.locator('main *').evaluateAll(els=>els.filter(el=>el.getBoundingClientRect().right>innerWidth).map(el=>[el.tagName, Math.round(el.getBoundingClientRect().width)]));
     issues.push({name,scale,...layout,outside});}
    assert.equal(layout.size,scale==='200%'?'32px':'16px');
    assert((await button.boundingBox()).height>=44);
   }
   const errors=await page.evaluate(async()=>(await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(v=>v.id));
   console.log('axe',name,errors); if(errors.length)issues.push({name,errors});
   const fields=await page.locator('form').evaluate(el=>Object.fromEntries(new FormData(el)));
   fields.email='review'+name+'@example.invalid';fields.password='synthetic form comparison only';
   async function submit(ref){const r=await ctx.request.post(origin+'/signup',{headers:{Origin:origin},form:{...fields,privacy_terms_ref:ref}});assert.match(r.headers()['cache-control'],/no-store/);return [r.status(),await r.text()];}
   const malformed=await submit('{');assert.equal(malformed[0],name==='absent'?503:400);
   const wrong=await submit(usable?JSON.stringify({...hidden,version:'other'}):fields.privacy_terms_ref);
   assert.equal(wrong[0],usable?403:503);
   const state=await config('state');assert.deepEqual(state,before);
   if(usable){
    await page.getByLabel('Email').fill(fields.email);await page.getByLabel('Password',{exact:true}).fill(fields.password);
    const [result]=await Promise.all([page.waitForResponse(r=>r.request().method()==='POST' && r.url()===origin+'/signup'),button.click()]);assert.equal(result.status(),202);
    assert(await page.getByRole('status').isVisible());
    const after=await config('state');assert.equal(after.matches,true);assert.equal(after.deliveries,before.deliveries+1);
   }
   console.log(name,JSON.stringify({usable,matchedHiddenReference:true,axe:errors,statuses:[malformed[0],wrong[0]],noEffectOnRefusals:true,retainedMatch:usable,viewport:320,textSizes:[16,32]}));
  }
 console.log('observations',JSON.stringify(issues));assert.deepEqual(issues,[]);
 }finally{if(browser)await browser.close();server.stdin.end();const [code]=await wait;assert.equal(code,0);}
})().catch(e=>{console.error(e);process.exitCode=1;});
