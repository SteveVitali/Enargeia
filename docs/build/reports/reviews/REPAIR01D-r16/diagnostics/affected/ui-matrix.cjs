const {createRequire}=require("node:module");
const {join,resolve}=require("node:path");
const {createInterface}=require("node:readline");
const {once}=require("node:events");
const {spawn}=require("node:child_process");
const {readFileSync}=require("node:fs");
const {randomUUID,createHash}=require("node:crypto");
const assert=require("node:assert/strict");
const base=process.cwd(), dir=__dirname, req=createRequire(join(base,"frontend/package.json"));
const {chromium}=req("playwright"), axe=req("axe-core"); const {expect}=req("@playwright/test");
const digest=b=>createHash("sha256").update(b).digest("hex");
async function run(){
 const fixture=spawn(join(base,".venv/bin/python"),["-u",join(base,"tests/engine/admin/admin01a1/browser_fixture.py")],{cwd:base,stdio:["pipe","pipe","inherit"]});
 const closed=once(fixture,"close"); const lines=createInterface({input:fixture.stdout})[Symbol.asyncIterator]();
 const read=async()=>JSON.parse((await lines.next()).value);
 const command=async(op,data)=>{fixture.stdin.write(JSON.stringify({op,...data})+"\n");return read()};
 let browser;const geometryFailures=[];
 try{
 const {origin}=await read();browser=await chromium.launch();assert.equal(browser.version(),"156.0.8078.4");
 const context=await browser.newContext({viewport:{width:320,height:780},permissions:["clipboard-read","clipboard-write"]});
 const p=await context.newPage(), mail=randomUUID()+"@example.invalid",secret=randomUUID()+"🧭";
 for(const row of JSON.parse(readFileSync(join(process.env.TMPDIR,"render.json")))){
  await p.setContent(row.html);
  assert.equal((await p.locator("p[role=status]").getAttribute("data-request"))===row.id,true);
  assert.equal((await p.locator("p[role=status]").getAttribute("data-generation"))===row.generation,true);
 }
 console.log("Django bytes to Chromium attributes: 3 positive ID and generation pairs exact");
 const audit=async(name)=>{
  await p.addScriptTag({content:axe.source}).catch(()=>{});
  await p.evaluate(axe.source);
  const ids=await p.evaluate(async()=> (await window.axe.run(document,{runOnly:{type:"tag",values:["wcag2a","wcag2aa","wcag21aa","wcag22aa"]}})).violations.map(x=>x.id));
  assert.deepEqual(ids,[]);
  for(const w of [320,720]) for(const n of [100,200]){
   await p.setViewportSize({width:w,height:780});
   await p.evaluate(v=>document.documentElement.style.fontSize=v+"%",n);
   const g=await p.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,clipped:[...document.querySelectorAll("main *,header *")].filter(e=>e.getBoundingClientRect().right>innerWidth+1).map(e=>[e.tagName,e.getAttribute("name"),Math.round(e.getBoundingClientRect().right)])}));
   if(g.width<g.scroll)geometryFailures.push([name,w,n,g.scroll]);
   console.log("layout",name,w,n,JSON.stringify(g));
  }
  await p.setViewportSize({width:320,height:780}); await p.evaluate(()=>document.documentElement.style.removeProperty("font-size"));
  console.log(name,"axe 0");
 };
 const visits=async(path)=>p.goto(origin+path);
 const input=()=>p.locator("[data-password-entry]");
 const paste=async(value)=>{
  await p.evaluate(s=>navigator.clipboard.writeText(s),value);
  await input().focus();await p.keyboard.press(process.platform==="darwin"?"Meta+v":"Control+v");
 };
 for (const path of ["/signup","/recover","/signin"]){
  await visits(path);await audit(path);
  const field=input();
  // Legitimate fixture data only. No secret is printed or included in an assertion diff.
  await paste(secret);await expect.poll(async()=>(await field.inputValue())===secret).toBe(true);
  await field.fill("");await paste("segment one\nsegment two");
  assert.equal(await field.evaluate(e=>e.validity.valid),false);
  assert.equal(await field.inputValue(),"");
  assert.match(await p.locator("#password-entry-status").textContent(),/refused/);
  console.log(path,"native clipboard single-line exact; owner-valid LF paste refused");
 }
 await visits("/signup");
 const js=await context.request.get(origin+"/workbench/assets/account.js");
 const bundled=readFileSync(join(base,"frontend/dist/account.js"));assert.equal(digest(await js.body()),digest(bundled));
 await p.getByLabel("Email").fill(mail);await input().fill(randomUUID());
 await p.getByRole("button",{name:"Create your account"}).click();
 await expect(p.locator('[data-state=accepted]')).toBeVisible();
 const proof=await command("delivery",{mailbox:mail,path:"/verify"});
 await visits("/verify");await p.getByLabel("Verification code").fill(proof.code);
 await p.getByRole("button",{name:"Verify your mailbox"}).click();await expect(p.locator('[data-state=active]')).toBeVisible();
 await visits("/recover");await p.getByLabel("Email").fill(mail);
 await p.getByRole("button",{name:"Request password-setting code"}).click();
 const reset=await command("delivery",{mailbox:mail,path:"/recover"});
 await visits("/recover");await p.getByLabel("Password-setting code",{exact:true}).fill(reset.code);
 await input().fill(secret);await p.getByRole("button",{name:"Set password",exact:true}).click();
 await expect(p.locator('[data-state=active]')).toBeVisible();
 await visits("/signin?next=%2Fworkbench%2Faccess");await p.getByLabel("Email").fill(mail);await input().fill(secret);
 await p.getByRole("button",{name:"Sign in",exact:true}).click();await expect(p.getByRole("link",{name:"Continue to workbench"})).toHaveAttribute("href","/workbench/access");
 await command("enable",{mailbox:mail,password:secret});await visits("/workbench/reauth");await audit("/workbench/reauth");
 await paste("fixture holder\nlinebreak");assert.equal(await input().evaluate(e=>e.validity.valid),false);
 console.log("reauth native LF refusal; genuine permitted account established");
 await visits("/workbench/access");await expect(p.getByRole("status")).toHaveText("Current registration checked.");
 const workjs=await context.request.get(origin+"/workbench/assets/workbench.js");assert.equal(digest(await workjs.body()),digest(readFileSync(join(base,"frontend/dist/workbench.js"))));
 console.log("Actual served hashes account",digest(bundled),"workbench",digest(await workjs.body()));
 const endpoint=origin+"/workbench/registration";
 const prob=(status,code)=>({type:"urn:enargeia:engine:error",status,code,detail:"fixture",request_id:"req_fixture",operation_id:"arch_c01_4",retryable:false,next_operation_ids:[],field_errors:[]});
 const cases=[
  [403,"application/json",{code:"fetch_metadata_required"}],[403,"application/json",{code:"csrf_rejected"}],
  [403,"application/json",{code:"origin_rejected"}],[403,"text/html","diagnostic omitted"],
  [403,"application/problem+json",prob(403,"forbidden")],[404,"application/problem+json",prob(404,"absent")],
  [404,"application/json",{code:"absent"}],[503,"application/problem+json",prob(503,"dependency_unavailable")],
  [401,"application/problem+json",prob(401,"unauthenticated")]
 ];
 for(const [status,type,body] of cases){
  await p.route(endpoint,route=>route.fulfill({status,contentType:type,body:typeof body==="string"?body:JSON.stringify(body)}));
  await p.reload();const banner=p.getByRole("status");await expect(banner).not.toHaveText("Checking current access…");
  await expect(banner).toBeVisible();await expect(p.locator("time")).toHaveCount(0);
  const name=typeof body==="string"?"untyped HTML":body.code;
  const recovery=p.getByRole("link",{name:/^(Sign in again|Reload this page)$/});
  console.log(status,type,name,"=>",await banner.textContent(),"action",await recovery.count()?await recovery.getAttribute("href"):"none");
  await p.unroute(endpoint);
 }
 await p.reload();await expect(p.getByRole("status")).toHaveText("Current registration checked.");
 await context.close();assert.deepEqual(geometryFailures,[], "reflow comparisons");
 }finally{if(browser)await browser.close();fixture.stdin.end();await closed}
}
run().catch(e=>{console.error(e.message);process.exitCode=1});
