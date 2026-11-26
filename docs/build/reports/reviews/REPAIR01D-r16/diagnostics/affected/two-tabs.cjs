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
 const visits=async(path)=>p.goto(origin+path);
 const input=()=>p.locator("[data-password-entry]");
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
 // The earlier single-tab sign-in returned to /workbench/access exactly.
 await visits("/workbench/logout");await p.getByRole("button",{name:"Sign out",exact:true}).click();
 await visits("/workbench/knowledge");assert.equal(new URL(p.url()).searchParams.get("next"),"/workbench/knowledge");
 const second=await context.newPage();await second.goto(origin+"/workbench/evaluation");
 assert.equal(new URL(second.url()).searchParams.get("next"),"/workbench/evaluation");
 await p.getByLabel("Email").fill(mail);await input().fill(secret);
 await p.getByRole("button",{name:"Sign in",exact:true}).click();
 const result=await p.getByRole("link",{name:"Continue to workbench"}).getAttribute("href");
 console.log("Single-tab continuation exact. Two tabs opened in order knowledge, evaluation; signed in from knowledge. First tab received",result);
 await second.close();
 assert.equal(result,"/workbench/knowledge","return to originating module after legitimate sign-in");
 await context.close();
 }finally{if(browser)await browser.close();fixture.stdin.end();await closed}
}
run().catch(e=>{console.error(e.message);process.exitCode=1});
