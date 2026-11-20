const assert = require("node:assert/strict");
const { once } = require("node:events");
const { spawn } = require("node:child_process");
const { createRequire } = require("node:module");
const { createInterface } = require("node:readline");
const { randomUUID, createHash } = require("node:crypto");
const path = require("node:path");
const fs = require("node:fs");
const root = process.cwd();
const { chromium } = createRequire(path.join(root, "frontend/package.json"))("playwright");
async function main() {
  const server = spawn(path.join(root, ".venv/bin/python"), ["-u", path.join(root, "tests/engine/admin/admin01a1/browser_fixture.py")], { cwd: root, stdio: ["pipe", "pipe", "inherit"] });
  const closed = once(server, "close");
  const lines = createInterface({ input: server.stdout })[Symbol.asyncIterator]();
  async function reply() { const m = await lines.next(); assert(!m.done); return JSON.parse(m.value); }
  async function control(op, fields) { server.stdin.write(JSON.stringify({op,...fields}) + "\n"); return reply(); }
  let browser;
  try {
    const { origin } = await reply();
    browser = await chromium.launch();
    assert.equal(browser.version(), "156.0.8078.4");
    const owner = await browser.newContext(), invite = await browser.newContext(), recovery = await browser.newContext();
    for (const ctx of [owner,invite,recovery]) await ctx.route("**/*", r => new URL(r.request().url()).origin === origin ? r.continue() : r.abort());
    const initiator = await invite.newPage(), page = await owner.newPage(), reset = await recovery.newPage();
    const email = randomUUID() + "@example.invalid", first = randomUUID(), holder = randomUUID(), next = randomUUID();
    const outcome = {};
    async function visit(p, url) { return p.goto(origin+url); }
    async function submit(p, name, status) {
      const completed = p.waitForResponse(r => r.request().method()==="POST" && r.request().isNavigationRequest());
      await p.getByRole("button", {name,exact:true}).click();
      const response = await completed; assert.equal(response.status(),status);
      assert(response.headers()["cache-control"].includes("no-store"));
    }
    async function observeEntry(p,key,fieldName) {
      const field=p.getByLabel(fieldName,{exact:true});
      outcome[key]=await field.evaluate(el => {
        const cases={};
        for(const [label,separator] of [["CR","\r"],["LF","\n"],["CRLF","\r\n"],["scalar","🌷"]]) {
          const text="discarded fixture"+separator+"sample"; el.value=text; cases[label]=el.value===text; el.value="";
        }return cases;
      });
    }
    async function signIn(p,password) {
      await visit(p,"/signin"); await p.getByLabel("Email",{exact:true}).fill(email); await p.getByLabel("Password",{exact:true}).fill(password); await submit(p,"Sign in",200);
    }
    async function setPassword(p,password,generation) {
      await visit(p,"/recover"); if(generation===2) await observeEntry(p,"reset","New password");
      await p.getByLabel("Email",{exact:true}).fill(email); await submit(p,"Request password-setting code",202);
      const {code}=await control("delivery",{mailbox:email,path:"/recover"}); assert(code);
      await p.getByRole("link",{name:"Enter password-setting code"}).click(); await p.getByLabel("Password-setting code",{exact:true}).fill(code);
      await p.getByLabel("New password",{exact:true}).fill(password); await submit(p,"Set password",200);
      assert.equal(await p.getByRole("status").getAttribute("data-generation"),String(generation));
    }
    const reg=origin+"/workbench/registration";
    async function direct() {
      const token=await page.locator('meta[name="csrf-token"]').getAttribute('content'); assert(token);
      return owner.request.get(reg,{headers:{Origin:origin,"X-CSRF-Token":token}});
    }
    await visit(initiator,"/signup"); await observeEntry(initiator,"signup","Password");
    await initiator.getByLabel("Email",{exact:true}).fill(email); await initiator.getByLabel("Password",{exact:true}).fill(first); await submit(initiator,"Create your account",202);
    const mail=await control("delivery",{mailbox:email,path:"/verify"}); assert(mail.code);
    await visit(page,"/verify"); await page.getByLabel("Verification code").fill(mail.code); await submit(page,"Verify your mailbox",200);
    assert.equal(await page.getByRole("status").getAttribute("data-generation"),"1");
    await visit(page,"/workbench/knowledge"); assert.equal(new URL(page.url()).pathname,"/signin"); await observeEntry(page,"signin","Password");
    await setPassword(reset,holder,2); await signIn(page,holder);
    const missing=page.waitForResponse(r=>r.url()===reg); await visit(page,"/workbench/knowledge");assert.equal((await missing).status(),503);
    const refused=await direct(); assert.equal(refused.status(),503);assert.equal((await refused.json()).code,"current_authority_unknown");
    await control("enable",{mailbox:email,password:holder}); const firstRead=page.waitForResponse(r=>r.url()===reg); await page.reload();assert.equal((await firstRead).status(),200);
    const initial=await (await direct()).json();assert(initial.items.length>0);await page.getByText("Current registration checked.",{exact:true}).waitFor();
    const assets={};for(const n of ["account.js","workbench.js","workbench.css"]){const response=await owner.request.get(origin+"/workbench/assets/"+n);assert.equal(response.status(),200);const body=await response.body();assert(body.equals(fs.readFileSync(path.join(root,"frontend/dist",n))));assets[n]=createHash("sha256").update(body).digest("hex");}
    const auth=await owner.newPage();await visit(auth,"/workbench/reauth");await observeEntry(auth,"step_up","Password");await auth.close();
    await setPassword(reset,next,3);
    const stale=page.waitForResponse(r=>r.url()===reg);await page.evaluate(()=>document.dispatchEvent(new Event("visibilitychange")));assert.equal((await stale).status(),401);
    await page.getByRole("link",{name:"Sign in again",exact:true}).waitFor();assert.equal(await page.locator("time").count(),0);assert.equal(await page.locator("li code").count(),0);
    await page.getByRole("link",{name:"Sign in again",exact:true}).click();await page.getByLabel("Email",{exact:true}).fill(email);await page.getByLabel("Password",{exact:true}).fill(next);await submit(page,"Sign in",200);
    // Capture the response consumed by this document while Chromium owns it.
    await page.addInitScript(endpoint => {
      const send = window.fetch;
      window.fetch = function(...args) {
        const result=send.apply(this,args);
        const [request,options]=args;
        if(typeof request==="string" && new URL(request,location.href).href===endpoint && options?.method==="GET") {
          window.fetch=send;
          window.firstBody=result.then(response=>response.clone().json());
        }
        return result;
      };
    },reg);
    const renewed=page.waitForResponse(r=>r.url()===reg&&r.request().resourceType()==="fetch");await page.getByRole("link",{name:"Continue to workbench"}).click();
    const response=await renewed;assert.equal(response.status(),200);const mounted=await page.evaluate(()=>window.firstBody);assert(mounted);const api=await direct();assert.equal(api.status(),200);assert.deepEqual(await api.json(),mounted);assert.equal(mounted.version,initial.version);assert.deepEqual(mounted.items,initial.items);
    for(const values of Object.values(outcome))assert.deepEqual(values,{CR:false,LF:false,CRLF:false,scalar:true});
    console.log(JSON.stringify({activation_generation:1,first_reset_generation:2,replacement_generation:3,default_status:503,default_code:"current_authority_unknown",permitted_status:200,stale_status:401,cleared_time_and_rows:true,renewed_mounted:200,renewed_direct:200,complete_body_equal:true,version:mounted.version,permitted_rows:mounted.items.length,assets,native_exact:outcome,layer:"synthetic; enabled registration uses fixture grant and witness"},null,2));
  } finally {if(browser)await browser.close();server.stdin.end();const [code]=await closed;assert.equal(code,0);}
}
main().catch(err=>{console.error(err.name+" "+(err.code||"failure")+" "+(err.stack||"").split("\n").find(s=>s.includes("holder-v2.cjs:")));process.exitCode=1;});
