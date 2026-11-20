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
 let browser;
 try{
 const {origin}=await read();browser=await chromium.launch();assert.equal(browser.version(),"156.0.8078.4");
 const context=await browser.newContext({viewport:{width:320,height:780},permissions:["clipboard-read","clipboard-write"]});
 const p=await context.newPage(), mail=randomUUID()+"@example.invalid",secret=randomUUID()+"🧭";
 const mismatches=[];
 for(const [path,member] of [["/recover","new_password"],["/signin","password"],["/signup","password"]]){
  await p.goto(origin+path);
  const outcome=await p.locator("[data-password-entry]").evaluate((e,member)=>{
   const input="first segment"+"\n"+"second segment";
   const before=()=>e.dispatchEvent(new InputEvent("beforeinput",{data:input,inputType:"insertText",bubbles:true,cancelable:true}));
   const blocked=before()===false && !e.validity.valid;
   e.value=input;
   let observed=false;e.addEventListener("input",evt=>{observed=evt.data===input},{once:true});
   e.dispatchEvent(new InputEvent("input",{data:input,inputType:"insertReplacementText",bubbles:true}));
   const body=new FormData(e.form).get(member);
   return {blockedBeforeInput:blocked,originalPresentInInput:observed,originalInForm:body===input,strippedInForm:body===input.replace("\n",""),valid:e.checkValidity()};
  },member);
  console.log(path,JSON.stringify(outcome));
  assert(outcome.blockedBeforeInput && outcome.originalPresentInInput);
  if(!outcome.originalInForm && outcome.valid)mismatches.push(path);
 }
 assert.equal(mismatches.length,0,"observable replacement must preserve the original or refuse form entry");
 await context.close();
 }finally{if(browser)await browser.close();fixture.stdin.end();await closed}
}
run().catch(e=>{console.error(e.message);process.exitCode=1});
