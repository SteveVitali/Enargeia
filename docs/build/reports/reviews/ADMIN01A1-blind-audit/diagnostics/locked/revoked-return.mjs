import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import {randomUUID} from 'node:crypto';
import assert from 'node:assert/strict';
const {chromium}=createRequire(resolve('package.json'))('playwright');
const project=resolve('..');
const proc=spawn(project+'/.venv/bin/python',['-u',project+'/tests/engine/admin/admin01a1/browser_fixture.py'],{cwd:project,stdio:['pipe','pipe','inherit']});
const done=once(proc,'close'),lines=createInterface({input:proc.stdout})[Symbol.asyncIterator]();
let browser;
try {
 const {origin}=JSON.parse((await lines.next()).value);
 const mailbox=randomUUID()+'@example.invalid', initial=randomUUID(), chosen='🌷'.repeat(80)+randomUUID().slice(0,10);
 const command=async(op,values)=>{proc.stdin.write(JSON.stringify({op,...values})+'\n');return JSON.parse((await lines.next()).value)};
 browser=await chromium.launch();const browserContext=await browser.newContext();const page=await browserContext.newPage();
 const at=path=>page.goto(origin+path);
 const submit=async(path,index,changes)=>{
  await at(path);
  const fields=await page.locator('form').nth(index).evaluate(form=>Object.fromEntries(new FormData(form)));
  return page.request.post(origin+path,{headers:{Origin:origin},form:{...fields,...changes}});
 };
 assert.equal((await submit('/signup',0,{email:mailbox,password:initial})).status(),202);
 const verify=await command('delivery',{mailbox,path:'/verify'});
 assert.equal((await submit('/verify',0,{token:verify.code})).status(),200);
 assert.equal((await submit('/recover',0,{email:mailbox})).status(),202);
 const reset=await command('delivery',{mailbox,path:'/recover'});
 assert.equal((await submit('/recover',1,{token:reset.code,new_password:chosen})).status(),200);
 await at('/signin');await page.getByLabel('Email').fill(mailbox);
 const box=page.getByLabel('Password',{exact:true});await box.focus();await page.keyboard.insertText(chosen);
 const stored=await box.inputValue();assert.equal([...stored].length,64);
 const response=page.waitForResponse(r=>r.url()===origin+'/signin'&&r.request().method()==='POST');
 await page.getByRole('button',{name:'Sign in'}).click();assert.equal((await response).status(),401);
 assert.equal((await submit('/signin',0,{email:mailbox,password:chosen})).status(),200);
 console.log('valid synthetic holder: direct reset 200; intended 90 scalar values (170 UTF-16 units); mounted input retained 64; sign-in using that input 401; direct fixed form POST using complete chosen value 200');
 await command('enable',{mailbox,password:chosen});
 const reg=origin+'/workbench/registration';const good=page.waitForResponse(r=>r.url()===reg);await at('/workbench');assert.equal((await good).status(),200);
 await page.getByText('Current registration checked.',{exact:true}).waitFor();

 await at('/workbench/knowledge'); await page.getByText('Current registration checked.',{exact:true}).waitFor();

 const peer=await (await browser.newContext()).newPage();
 const recovery=async(index, changes)=>{
   await peer.goto(origin+'/recover');
   const fields=await peer.locator('form').nth(index).evaluate(f=>Object.fromEntries(new FormData(f)));
   return peer.request.post(origin+'/recover',{headers:{Origin:origin},form:{...fields,...changes}});
 };
 assert.equal((await recovery(0,{email:mailbox})).status(),202);
 const replacement=await command('delivery',{mailbox,path:'/recover'});
 assert.equal((await recovery(1,{token:replacement.code,new_password:randomUUID()})).status(),200);
 await page.bringToFront();await page.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
 await page.getByRole('status').filter({hasText:/Session ended|Current access is restricted/}).waitFor();
 const links=await page.locator('a[href^="/signin"]').count();
 console.log('after legitimate holder reset in another browser context:',new URL(page.url()).pathname,'banner:',await page.getByRole('status').innerText(),'links to sign-in:',links);
 assert.equal(links,0);assert.equal(new URL(page.url()).pathname,'/workbench/knowledge');
 const direct=await page.request.get(origin+'/workbench/knowledge',{maxRedirects:0}); console.log('fresh protected navigation',direct.status(),direct.headers().location);
 assert.equal(direct.status(),302); assert.equal(direct.headers().location,'/signin?next=/workbench/knowledge');
}finally{await browser?.close();proc.stdin.end();const [status,signal]=await done;assert.equal(status,0);assert.equal(signal,null)}
