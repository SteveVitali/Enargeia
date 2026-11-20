/* Isolated rendering only. All requests are answered by this page fixture. */
const {readFileSync,mkdirSync,writeFileSync}=require("node:fs");
const {execFileSync}=require("node:child_process");
const {createHash}=require("node:crypto");
const {createRequire}=require("node:module");
const path=require("node:path"),assert=require("node:assert/strict");
const wt=process.cwd(), base="071489fbb8002f6e433c18f0195fb787ca8228c0";
const load=createRequire(path.join(wt,"frontend/package.json"));
const {chromium}=load("playwright"), esbuild=load("esbuild");
const hash=b=>createHash("sha256").update(b).digest("hex");
async function check(){
const browser=await chromium.launch(); assert.equal(browser.version(),"156.0.8078.4");
const root=path.join(__dirname,"variants-second");
const original=p=>readFileSync(path.join(wt,p),"utf8");
const old=p=>execFileSync("git",["show",base+":"+p],{encoding:"utf8"});
const account="frontend/src/account.ts", shell="frontend/src/index.tsx";
const expected={reveal:true,notice:true,reload:true,absent:true};
try{
 for(const name of ["head","before","label","help","reload","absent"]){
  const p=await browser.newPage();p.on("pageerror",e=>console.log("page error",e.name));const dir=path.join(root,name);mkdirSync(dir,{recursive:true});
  let a=name==="before"?"":original(account),s=name==="before"?old(shell):original(shell);
  if(name==="label")a=a.replace('show ? "Hide password"', 'show ? "Show password"');
  if(name==="help")a=a.replace('notice.textContent = message','notice.textContent = ""');
  if(name==="reload")s=s.replace('href={modulePath}', 'href="/workbench"');
  if(name==="absent")s=s.replace('? "absent" : "unreadable"', '? "unreadable" : "unreadable"');
  for(const [module,source,loader] of [["workbench",s,"tsx"],["account",a,"ts"]]){
   const filepath=path.join(dir,module+"."+loader);writeFileSync(filepath,source);
   const artifact=await esbuild.build({jsx:"automatic",absWorkingDir:path.join(wt,"frontend"),stdin:{contents:readFileSync(filepath,"utf8"),loader,resolveDir:path.join(wt,"frontend/src"),sourcefile:filepath},bundle:true,minify:true,format:"esm",target:"es2022",outfile:path.join(dir,module+".js"),write:true});
  }
  const org="http://localhost:18077",end=org+"/workbench/registration";
  let body,status,type;
  const tpl=name==="before"?"before":"head";
  await p.route("**/*",async route=>{
   const u=new URL(route.request().url());assert.equal(u.origin,org);
   if(u.href===end)return route.fulfill({status,contentType:type,body:JSON.stringify(body)});
   if(u.pathname.endsWith(".js")||u.pathname.endsWith(".css")){
    const file=path.join(dir,path.basename(u.pathname));return route.fulfill({path:file,contentType:u.pathname.endsWith(".js")?"text/javascript":"text/css"});
   }
   const file=u.pathname==="/signup"?"signup-"+tpl:"workbench";
   return route.fulfill({path:path.join(__dirname,"variants",file+".html"),contentType:"text/html; charset=utf-8"});
  });
  await p.goto(org+"/signup");
  const f=p.locator("input[name=password]");const v="local comparison only 🌒";await f.fill(v);
  const show=p.getByRole("button",{name:"Show password",exact:true});let reveal=false;
  if(await show.count()){await show.click();reveal=await p.getByRole("button",{name:"Hide password",exact:true}).isVisible() && (await f.inputValue())===v;}
  await f.fill("");await f.focus();await p.keyboard.insertText("first line\nsecond line");
  const notice=await p.locator("#password-entry-status").count()!==0 && /refused/.test(await p.locator("#password-entry-status").textContent()) && !await f.evaluate(e=>e.validity.valid);
  async function present(st,t,b){
   status=st;type=t;body=b;await p.goto(org+"/workbench/knowledge");
   await p.waitForFunction(()=>{const s=document.querySelector("[role=status]")?.textContent;return s&&!s.includes("Checking current access");});
   return p.getByRole("status").textContent();
  }
  const recovered=await present(403,"application/json",{code:"csrf_rejected"});const link=p.getByRole("link",{name:"Reload this page",exact:true});
  const reload=await link.count()===1 && await link.getAttribute("href")==="/workbench/knowledge";
  const prob={type:"urn:enargeia:engine:error",status:404,code:"absent",request_id:"req_fixture",detail:"fixture",retryable:false,operation_id:null,next_operation_ids:[],field_errors:[]};
  const absent=(await present(404,"application/problem+json",prob))==="Registration is inaccessible or absent.";
  const got={reveal,notice,reload,absent};const missed=Object.keys(expected).filter(k=>got[k]!==expected[k]);
  console.log(name,JSON.stringify({missed,got,accountBundle:hash(readFileSync(path.join(dir,"account.js"))),shellBundle:hash(readFileSync(path.join(dir,"workbench.js"))),recovery:recovered}));
  assert.deepEqual(missed,{head:[],before:["reveal","notice","reload","absent"],label:["reveal"],help:["notice"],reload:["reload"],absent:["absent"]}[name],name);
  await p.close();
 }
}finally{await browser.close()}
}
check().catch(e=>{console.error(e.message);process.exitCode=1});
