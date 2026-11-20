const {createRequire}=require("node:module"),{spawn}=require("node:child_process"),{once}=require("node:events"),{createInterface}=require("node:readline");
const {readFileSync,realpathSync}=require("node:fs"),{resolve}=require("node:path"),{createHash,randomUUID}=require("node:crypto"),assert=require("node:assert/strict");
const w=process.cwd(),req=createRequire(resolve(w,"frontend/package.json"));
const {chromium,expect}=req("@playwright/test");
const hash=b=>createHash("sha256").update(b).digest("hex");
async function run(browser,js,mode) {
 const proc=spawn(resolve(w,'.venv/bin/python'),['-u',resolve(w,'tests/engine/admin/admin01a1/browser_fixture.py')],{cwd:w,stdio:['pipe','pipe','inherit']});
 const end=once(proc,'close'),lines=createInterface({input:proc.stdout})[Symbol.asyncIterator](),read=async()=>JSON.parse((await lines.next()).value);
 let contexts=[];
 try {
 const {origin}=await read(), mailbox=randomUUID()+'@example.invalid';
 const command=async(op,data)=>{proc.stdin.write(JSON.stringify({op,...data})+'\n');return read();};
 const newCtx=async(options)=>{const ctx=await browser.newContext(options);contexts.push(ctx);await ctx.route('**/*',r=>{if(new URL(r.request().url()).origin!==origin)throw Error('nonlocal request');return r.continue()});return ctx};
 const ctx=await newCtx({javaScriptEnabled:js}), page=await ctx.newPage(), rec=await newCtx({javaScriptEnabled:js}), second=await rec.newPage();
 const suffix=mode==='escaped'?'\rA\nB\r\nC\\n"🪷 e\u0301':'\\n"🪷 e\u0301';
 const first='signup '+randomUUID()+suffix, secret='chosen '+randomUUID()+suffix, replacement='replacement '+randomUUID()+suffix;
 const rep=s=>mode==='escaped'?JSON.stringify(s).replace(/[\u0080-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0')):s;
 const native={};const receipts={};
 async function field(p,k,value) {
   const input=p.locator('#account-password'); assert.equal(await input.getAttribute('type'),'password');
   if(!(k in native)){
    native[k]=[];
    for(const sep of ['\r','\n','\r\n']){
     const original='discarded fixture'+sep+'sample';
     const observed=await input.evaluate((el,s)=>{el.value=s;const equal=el.value===s;const stripped=el.value===s.replace(/[\r\n]/g,'');el.value='';return {equal,stripped}},original);
     assert.deepEqual(observed,{equal:false,stripped:true});native[k].push(observed);
    }
   }
   if(mode==='escaped'){const link=p.getByRole('link',{name:'Use escaped password entry'});await link.focus();await p.keyboard.press('Enter');await expect(input).toHaveAttribute('name','password_json');}
   await p.bringToFront();await p.waitForFunction(()=>document.querySelector('link[rel="stylesheet"]').sheet?.cssRules.length>0,undefined,{polling:50});
   for(const [width,scale] of [[320,1],[800,2]]){
    await p.setViewportSize({width,height:900});await p.evaluate(s=>document.documentElement.style.fontSize=(s*100)+'%',scale);
    const m=await p.evaluate(()=>({width:innerWidth,doc:document.documentElement.scrollWidth,font:parseFloat(getComputedStyle(document.body).fontSize), controls:[...document.querySelectorAll('.account > a, form input:not([type=hidden]), form button')].flatMap(el=>{const r=el.getBoundingClientRect();return r.width && r.height?[{tag:el.tagName,width:r.width,height:r.height}]:[]})}));
    assert.equal(m.width,width);assert.equal(m.font,16*scale);assert.equal(m.doc,width,k+' '+width+' reflow');assert.ok(m.controls.every(r=>r.width>=44 && r.height>=44),k+' target');
   }
   if(js){await p.evaluate(req('axe-core').source);const failures=await p.evaluate(async()=> (await window.axe.run()).violations.map(x=>x.id));assert.deepEqual(failures,[],k);}
   await p.evaluate(()=>document.documentElement.style.removeProperty('font-size'));
   console.log('layout',js,mode,k,'320/16 and 800/32 no overflow; visible action/input targets >=44x44; axe',js?'passed':'script-free');
   await input.fill(rep(value));assert.ok(await input.inputValue()===rep(value));return input;
 }
 async function post(p,title,status) {
  const wait=p.waitForResponse(r=>r.request().method()==='POST' && r.request().isNavigationRequest());
  await p.getByRole('button',{name:title,exact:true}).click(); const r=await wait;
  assert.equal(r.status(),status,title);assert.match(r.headers()['cache-control'],/no-store/);
 }
 async function reset(p,value) {
  await p.goto(origin+'/recover');await p.getByLabel('Email').fill(mailbox);await post(p,'Request password-setting code',202);
  const {code}=await command('delivery',{mailbox,path:'/recover'});await p.getByRole('link',{name:'Enter password-setting code'}).click();
  await field(p,'recover',value);await p.getByLabel('Password-setting code',{exact:true}).fill(code);await post(p,'Set password',200);
 }
 async function signin(p,value) {
  await p.goto(origin+'/workbench/meaning');assert.equal(new URL(p.url()).searchParams.get('next'),'/workbench/meaning');
  await field(p,'signin',value);await p.getByLabel('Email').fill(mailbox);await post(p,'Sign in',200);
  await expect(p.getByRole('link',{name:'Continue to workbench'})).toHaveAttribute('href','/workbench/meaning');
  await p.getByRole('link',{name:'Continue to workbench'}).click();
 }
 const endpoint=origin+'/workbench/registration';
 const direct=async(c,p)=>c.request.get(endpoint,{headers:{Origin:origin,'X-CSRF-Token':await p.locator('meta[name="csrf-token"]').getAttribute('content')}});
 await page.goto(origin+'/signup');
 for(const name of ['account.js','workbench.js','workbench.css']){
  const resource=await ctx.request.get(origin+'/workbench/assets/'+name);assert.equal(resource.status(),200);
  const actual=hash(await resource.body());assert.equal(actual,hash(readFileSync(resolve(w,'frontend/dist',name))));receipts[name]=actual;
 }
 await field(page,'signup',first);await page.getByLabel('Email').fill(mailbox);await post(page,'Create your account',202);
 const {code}=await command('delivery',{mailbox,path:'/verify'});await page.getByRole('link',{name:'Enter verification code'}).click();
 await page.getByLabel('Verification code').fill(code);await post(page,'Verify your mailbox',200);
 await reset(second,secret);await signin(page,secret);
 assert.equal((await direct(ctx,page)).status(),503);assert.ok((await command('enable',{mailbox,password:secret})).ok);
 await page.goto(origin+'/workbench/reauth');await field(page,'reauth',secret);await post(page,'Confirm your password',200);
 const monitor=await newCtx({javaScriptEnabled:true,storageState:await ctx.storageState()}), mounted=await monitor.newPage();
 async function compare(p,c) {
  await p.addInitScript(endpoint=>{const fetch=window.fetch;window.fetch=function(...args){const result=fetch.apply(this,args);if(new URL(args[0],location.href).href===endpoint && !window.fixtureObservedBody)window.fixtureObservedBody=result.then(r=>r.clone().json());return result;};},endpoint);
  const before=p.waitForResponse(r=>r.url()===endpoint&&r.request().resourceType()==='fetch');
  await p.goto(origin+'/workbench/meaning'); const r=await before;assert.equal(r.status(),200);
  const d=await direct(c,p);assert.equal(d.status(),200);const a=await p.evaluate(()=>window.fixtureObservedBody),b=await d.json();assert.ok(a.items.length);assert.deepEqual(a,b);
  await expect(p.getByRole('status')).toHaveText('Current registration checked.');return a;
 }
 await compare(mounted,monitor);await reset(second,replacement);
 const stopped=mounted.waitForResponse(r=>r.url()===endpoint);
 await mounted.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));assert.equal((await stopped).status(),401);
 await expect(mounted.getByRole('status')).toContainText('Sign in again');assert.equal(await mounted.locator('time').count(),0);
 await signin(page,replacement);assert.ok((await command('enable',{mailbox,password:replacement})).ok);
 const restored=await newCtx({javaScriptEnabled:true,storageState:await ctx.storageState()});await compare(await restored.newPage(),restored);
 console.log(JSON.stringify({mode,formScripts:js,journey:'signup, verify, ordinary reset, sign-in, 503 default, exact-original owner login, step-up, permitted mounted/direct, separate ordinary replacement, stale mounted 401/display retired, originating return and complete new mounted/direct equality',native,assets:receipts}));
 } finally {for(const ctx of contexts.reverse())await ctx.close();proc.stdin.end();const [rc]=await end;assert.equal(rc,0);}
}
(async()=>{const browser=await chromium.launch();try{assert.equal(browser.version(),'156.0.8078.4');const cdp=await browser.newBrowserCDPSession();const info=await cdp.send('SystemInfo.getProcessInfo');const pid=info.processInfo.find(p=>p.type==='browser').id;const exe=require('node:child_process').execFileSync('ps',['-p',String(pid),'-o','comm='],{encoding:'utf8'}).trim();assert.ok(exe.includes('1248'));console.log('actual browser executable',exe);console.log('browser',browser.version(),chromium.executablePath(),'module',realpathSync(req.resolve('@playwright/test')));for(const js of [true,false])for(const mode of ['escaped'])await run(browser,js,mode);}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1});
